# Module: utnetwork

## Scope
Owns TCP sockets and basic HTTP GET.

## Spec
`specs/utnetwork.json`.

## Tests
`tests/t_utnetwork_*.pli`.

## Style
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Qt 5 expansion (Task 10)
- `UTcpSocket` private record is `{TAG, FD, LAST_ERR}` (tail-only extension from `{TAG, FD}`). Every overlay on a `UTcpSocket` handle inside `utnetwork.pli` must declare all three fields in this order. `LAST_ERR` starts at `UErr_None` (0) and is maintained (together with `UError_Set`) by `Connect`, `Write`, `Write_Data`, `Read_Into`, `Bytes_Available`, `Local_Port`, `Peer_Port`, and `Peer_Address`; `Close` sets `FD = -1` and preserves `LAST_ERR`.
- `UTcpSocket_Write_Data(socket, data, length)` and `UTcpSocket_Read_Into(socket, buffer, capacity)` take plain `POINTER` buffers and `INT32` lengths, never PL/I varying-string descriptors. Writes are binary-safe exact length (loops short native `send()` calls, uses `MSG_NOSIGNAL` where defined) and return `length` or negative `UErr_*`; reads do a single native `recv()` of at most `capacity` bytes, write no terminator, and return exact byte count (`0` for capacity `0` or clean EOF, negative `UErr_*` on failure). Error codes: `-3` `UErr_Invalid_Argument` (bad handle, negative length/capacity, NULL data/buffer with positive length/capacity), `-6` `UErr_Invalid_State` (`FD < 0` for I/O or unavailable local/peer address/port), `-7` `UErr_Network` (native transport error). `UErr_Network = -7` lives in `utcore` and `UError_Text`. `UTcpSocket_Error_Text` delegates to `UError_Text(UTcpSocket_Error(socket))`.
- Client socket I/O remains synchronous/blocking; no nonblocking event-loop polling or async socket signals are introduced. `UTcpSocket_State` is a pure query (`getpeername` plus zero-timeout `select` + non-consuming `MSG_PEEK`) because `getpeername` still succeeds after peer FIN on Windows. `UTcpSocket_Peer_Address` returns numeric IP text (`getnameinfo` `NI_NUMERICHOST`), or `''` on error with `Error` set (`''` is never a valid IP address).
- Loopback test fixtures live at the bottom of `utnetwork_shim.c` under `utnet_test_*` (C threads, no PL/I callbacks). Listeners are nonblocking and polled with a `stop_flag`; **accepted sockets must be explicitly reset to blocking** (`ut_test_set_blocking`) because Winsock `accept` inherits nonblocking mode from a nonblocking listener (verified trap: unguarded inherit caused immediate `WSAEWOULDBLOCK` then RST `10053`). `utnet_test_server_join` sets `stop_flag`, joins the thread, and only then closes the listen fd. Echo sockets carry a 5s `SO_RCVTIMEO` guard against hung tests.

## Qt 5 expansion (Task 11)
- `UNetworkAccessManager` private record is `{TAG2, TIMEOUT_MS, LAST_STATUS, LAST_ERROR}` (tail-only extension from `{TAG2}`); every overlay on a manager handle in `utnetwork.pli` must declare all four fields. `New` initializes `TIMEOUT_MS = UNetworkAccessManager_Default_Timeout` (5000 ms), `LAST_STATUS = 0`, `LAST_ERROR = 0`.
- `Get_Into(manager, url, buffer, capacity)` is experimental plain-HTTP/1.x GET (`http://` prefix required; `https://` and other schemes return `-11` `UErr_Unsupported_Scheme`). Body framing supports `Content-Length` or connection-close; any `Transfer-Encoding` header returns `-10` `UErr_Malformed_Response` (no chunked decoding). No redirects, TLS, auth, cookies, or proxies.
- `Get_Into` writes nothing and no NUL terminator on failure (caller buffer untouched); on success writes exact body bytes and returns body length (`0` for an empty body). Error codes: `-3` invalid manager/args (capacity < 0, NULL buffer with capacity > 0, empty host, non-numeric or out-of-range port, host > 255 or path > 1023 bytes), `-7` `UErr_Network` (connect/send/recv failure or EOF before full Content-Length body), `-8` `UErr_Buffer_Too_Small` (body exceeds capacity), `-9` `UErr_Timeout` (monotonic deadline exceeded in nonblocking connect/send/recv), `-10` malformed/incomplete headers or Transfer-Encoding. HTTP 404/500 with complete bodies are successes (return length, `Last_Error = 0`, `Last_Status` = code). `Last_Status` is set once a valid `HTTP/1.x NNN` status line is parsed (so nonzero on `-8` and post-header `-7`/`-9`), `0` otherwise. Manager is reusable after any error; legacy `UNetworkAccessManager_Get` is unchanged.
- C HTTP client `utnet_http_get_into` in `utnetwork_shim.c` returns Ut error codes directly; caller `buf` is only written via memcpy after full success (C buffers `min(body_len, cap)` / `cap+1` bytes). Windows loopback drops SYNs to unlistened high ports (causing timeout `-9` rather than immediate RST), so tests verify deterministic `-7` via local name failure (`http://bad host/`).
- Raw-response fixture `utnet_test_http_server_start(resp, resp_len, delay_ms)` (mode 2) copies `payload` before creating its thread (avoid the thread-start race), reads request headers, waits `delay_ms` in 10 ms slices checking `stop_flag`, sends exact payload, `shutdown`s write side, sleeps 15 ms, closes, and exits. `utnet_test_clock_ms()` returns monotonic ms modulo 2,000,000,000 as a 32-bit int (64-bit C return interop avoided). `utnet_test_server_join` frees `payload`.

