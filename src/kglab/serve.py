"""A read-only SPARQL endpoint over the on-disk store (the SPARQL 1.1 Protocol, query operation only).

``kglab serve`` binds to localhost by default. It is read-only three times over: the store is opened
read-only, only the query operation exists (an ``update`` parameter is refused with 403), and the query
parser rejects update syntax. It is also offline: pyoxigraph evaluates ``SERVICE`` by making HTTP requests
and has no switch to turn that off, so a query that uses the ``SERVICE`` keyword is refused before it runs
(see :func:`uses_service`). Queries see the union of all named graphs as their default graph; ``GRAPH``
patterns reach the provenance of every triple.

It answers only a request whose ``Host`` names the machine by ``localhost`` or an IP address (see
:func:`host_allowed`), so a web page cannot reach it through a DNS name it re-points to this machine (DNS
rebinding).

Limits: there is no query timeout (pyoxigraph has none), so the endpoint is for local use, not for the open
internet. Request bodies over 1 MB are refused.
"""

from __future__ import annotations

import csv
import io
import ipaddress
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pyoxigraph as ox

MAX_BODY = 1_000_000
ENDPOINT = "/sparql"

_RESULT_FORMATS = {
    "application/sparql-results+json": ox.QueryResultsFormat.JSON,
    "application/json": ox.QueryResultsFormat.JSON,
    "application/sparql-results+xml": ox.QueryResultsFormat.XML,
    "text/csv": ox.QueryResultsFormat.CSV,
    "text/tab-separated-values": ox.QueryResultsFormat.TSV,
}
_GRAPH_FORMATS = {
    "application/n-triples": ox.RdfFormat.N_TRIPLES,
    "text/turtle": ox.RdfFormat.TURTLE,
}


class QueryError(ValueError):
    """A query that cannot be run: a syntax error, an update, a federated query, or an evaluation error."""


# Everything that is not SPARQL code: string literals (long forms first), IRI references and comments. The
# IRIREF character class is the grammar's, so a match never spans whitespace, "{" or "}": it can never hide
# a SERVICE clause, which needs a group graph pattern after the keyword.
_NOT_CODE = re.compile(
    r"\\[_~.\-!$&'()*+,;=/?#@%]"  # an escape in a prefixed name (PN_LOCAL_ESC): \' there opens no string
    r"|'''(?:[^'\\]|\\.|'(?!''))*'''"
    r'|"""(?:[^"\\]|\\.|"(?!""))*"""'
    r"|'(?:[^'\\\n\r]|\\.)*'"
    r'|"(?:[^"\\\n\r]|\\.)*"'
    r'|<[^<>"{}|^`\\\x00-\x20]*>'
    r"|#[^\n\r]*",
    re.DOTALL,
)
# The keyword, not a variable (?service), a prefixed name (service:x, ex:service) or part of a longer name.
_SERVICE = re.compile(r"(?<![\w?$:.-])service(?![\w:.-])", re.IGNORECASE)


# SPARQL code-point escapes, which the parser decodes before it tokenises: a keyword can be spelt with them.
_ESCAPE = re.compile(r"\\u([0-9A-Fa-f]{4})|\\U([0-9A-Fa-f]{8})")


def _decode(match: re.Match[str]) -> str:
    code = int(match.group(1) or match.group(2), 16)
    return chr(code) if code <= 0x10FFFF else match.group(0)


def uses_service(text: str) -> bool:
    """Whether the query uses the ``SERVICE`` keyword outside strings, IRIs and comments.

    The check fails closed: the text is scanned as written and with its ``\\u`` escapes decoded, and
    anything that is not clearly a string, an IRI or a comment is read as code, so an odd but valid query
    may be refused, but a federated one is never let through.
    """
    return any(_SERVICE.search(_NOT_CODE.sub(" ", t)) for t in (text, _ESCAPE.sub(_decode, text)))


# FROM <iri> (not FROM NAMED): the default graph here is the union of every graph, which FROM does not change.
_FROM = re.compile(r"(?<![\w?$:.-])from(?![\w:.-])(?!\s*named(?![\w:.-]))", re.IGNORECASE)
FROM_NOTE = (
    "FROM is not applied here: the default graph is the union of every graph. "
    "Use GRAPH <iri> { … } to read one graph."
)


def uses_from(text: str) -> bool:
    """Whether the query has a ``FROM`` clause (not ``FROM NAMED``) outside strings, IRIs and comments."""
    return bool(_FROM.search(_NOT_CODE.sub(" ", text)))


def open_read_only(store_dir: Path) -> ox.Store:
    return ox.Store.read_only(str(store_dir))


def _pick[F](accept: str, formats: dict[str, F], default: str) -> tuple[F, str]:
    for part in accept.split(","):
        media = part.split(";")[0].strip().lower()
        if media in formats:
            return formats[media], media
    return formats[default], default


def answer_csv(body: bytes) -> bytes:
    """A CSV answer with each "graphs" cell's items sorted, as the explorer's Download CSV writes it.

    A column named ``graphs`` holds a space-separated list whose order the engine does not fix (the digest
    sorts it too, ``site/src/canon.js``). Any other answer is returned as it is.
    """
    rows = list(csv.reader(io.StringIO(body.decode("utf-8"), newline="")))
    if not rows or "graphs" not in rows[0]:
        return body
    i = rows[0].index("graphs")
    for row in rows[1:]:
        if i < len(row):
            row[i] = " ".join(sorted(row[i].split(" ")))
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\r\n").writerows(rows)
    return out.getvalue().encode("utf-8")


def run_query(store: ox.Store, text: str, accept: str = "") -> tuple[bytes, str]:
    """Run one query; returns the serialised result and its media type (chosen from ``accept``)."""
    if uses_service(text):
        msg = "federated queries (SERVICE) are not run: the store is queried offline"
        raise QueryError(msg)
    try:  # evaluation is lazy: errors can come while the results are written, so both steps are inside
        result = store.query(text, use_default_graph_as_union=True)
        if isinstance(result, ox.QueryTriples):
            graph_format, media = _pick(accept, _GRAPH_FORMATS, "application/n-triples")
            body = result.serialize(format=graph_format)
        else:
            results_format, media = _pick(accept, _RESULT_FORMATS, "application/sparql-results+json")
            body = result.serialize(format=results_format)
    except SyntaxError as e:
        msg = f"not a valid SPARQL query (updates are not accepted): {e}"
        raise QueryError(msg) from e
    except (OSError, RuntimeError) as e:  # pyoxigraph raises either for an evaluation error
        raise QueryError(str(e)) from e
    assert body is not None  # serialize() returns bytes when no output is given
    return body, media


def host_allowed(header: str | None) -> bool:
    """True if a ``Host`` header names this machine as ``localhost`` or an IP address, with an optional port.

    A DNS name is refused, whatever it resolves to: a page served under a name its owner later points at
    127.0.0.1 (DNS rebinding) would otherwise read the endpoint through the browser. A missing header is
    refused too; every browser and HTTP/1.1 client sends one."""
    host = (header or "").strip()
    if host.startswith("["):  # an IPv6 address, as RFC 3986 writes it in a Host
        name, bracket, port = host[1:].partition("]")
        if not bracket or (port and not port.startswith(":")):
            return False
        port = port[1:]
    else:
        name, _, port = host.partition(":")
    if port and not (port.isascii() and port.isdigit()):
        return False
    if name.lower() == "localhost":
        return True
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True


def make_handler(store: ox.Store) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "kglab-sparql"

        def _send(self, status: HTTPStatus, body: bytes, media: str = "text/plain; charset=utf-8") -> None:
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _answer(self, params: dict[str, list[str]], body_query: str | None = None) -> None:
            if "update" in params:
                self._send(HTTPStatus.FORBIDDEN, b"this endpoint is read-only: no update operation\n")
                return
            queries = ([body_query] if body_query is not None else []) + params.get("query", [])
            if len(queries) != 1:
                self._send(HTTPStatus.BAD_REQUEST, b"give exactly one query\n")
                return
            try:
                body, media = run_query(store, queries[0], self.headers.get("Accept", ""))
            except QueryError as e:
                self._send(HTTPStatus.BAD_REQUEST, f"{e}\n".encode())
                return
            self._send(HTTPStatus.OK, body, media)

        def _foreign(self) -> bool:
            """Refuse, and say so, a request whose Host is not this machine by name or address."""
            if host_allowed(self.headers.get("Host")):
                return False
            self._send(HTTPStatus.FORBIDDEN, b"the Host must be localhost or an IP address\n")
            return True

        def do_GET(self) -> None:
            if self._foreign():
                return
            url = urlsplit(self.path)
            if url.path != ENDPOINT:
                self._send(HTTPStatus.NOT_FOUND, f"the SPARQL endpoint is {ENDPOINT}\n".encode())
                return
            self._answer(parse_qs(url.query))

        def do_POST(self) -> None:
            if self._foreign():
                return
            url = urlsplit(self.path)
            if url.path != ENDPOINT:
                self._send(HTTPStatus.NOT_FOUND, f"the SPARQL endpoint is {ENDPOINT}\n".encode())
                return
            declared = self.headers.get("Content-Length") or "0"
            if not (declared.isascii() and declared.isdigit()):  # a negative length blocks until EOF
                self._send(HTTPStatus.BAD_REQUEST, b"Content-Length must be a non-negative integer\n")
                return
            length = int(declared)
            if length > MAX_BODY:
                self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, b"request body over 1 MB\n")
                return
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            media = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if media == "application/sparql-query":
                self._answer(parse_qs(url.query), body_query=raw)
            elif media == "application/x-www-form-urlencoded":
                self._answer(parse_qs(raw) | parse_qs(url.query))
            else:
                self._send(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, b"use application/sparql-query or a form\n")

        def log_message(self, format: str, *args: object) -> None:
            pass  # quiet: queries may be long; the CLI prints the address once

    return Handler


def make_server(store_dir: Path, host: str = "127.0.0.1", port: int = 7878) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(open_read_only(store_dir)))


def serve(store_dir: Path, host: str = "127.0.0.1", port: int = 7878) -> None:  # pragma: no cover - blocks
    server = make_server(store_dir, host, port)
    print(f"read-only SPARQL endpoint on http://{host}:{server.server_port}{ENDPOINT} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
