# Module: utnetwork

## Scope
Owns TCP sockets and basic HTTP GET.

## Spec
`specs/utnetwork.json`.

## Tests
`tests/t_utnetwork_*.pli`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Qt 5 expansion (Task 10)
- `UTcpSocket` private record is `{TAG, FD, LAST_ERR}` (tail-only extension from `{TAG, FD}`). Every overlay on a `UTcpSocket` handle inside `utnetwork.pli` must declare all three fields in this order. `LAST_ERR` starts at `UErr_None` (0) and is maintained (together with `UError_Set`) by `Connect`, `Write`, `Write_Data`, `Read_Into`, `Bytes_Available`, `Local_Port`, `Peer_Port`, and `Peer_Address`; `Close` sets `FD = -1` and preserves `LAST_ERR`.
- `UTcpSocket_Write_Data(socket, data, length)` and `UTcpSocket_Read_Into(socket, buffer, capacity)` take plain `POINTER` buffers and `INT32` lengths, never PL/I varying-string descriptors. Writes are binary-safe exact length (loops short native `send()` calls, uses `MSG_NOSIGNAL` where defined) and return `length` or negative `UErr_*`; reads do a single native `recv()` of at most `capacity` bytes, write no terminator, and return exact byte count (`0` for capacity `0` or clean EOF, negative `UErr_*` on failure). Error codes: `-3` `UErr_Invalid_Argument` (bad handle, negative length/capacity, NULL data/buffer with positive length/capacity), `-6` `UErr_Invalid_State` (`FD < 0` for I/O or unavailable local/peer address/port), `-7` `UErr_Network` (native transport error). `UErr_Network = -7` lives in `utcore` and `UError_Text`. `UTcpSocket_Error_Text` delegates to `UError_Text(UTcpSocket_Error(socket))`.
- Client socket I/O remains synchronous/blocking; no nonblocking event-loop polling or async socket signals are introduced. `UTcpSocket_State` is a pure query (`getpeername` plus zero-timeout `select` + non-consuming `MSG_PEEK`) because `getpeername` still succeeds after peer FIN on Windows. `UTcpSocket_Peer_Address` returns numeric IP text (`getnameinfo` `NI_NUMERICHOST`), or `''` on error with `Error` set (`''` is never a valid IP address).
- Loopback test fixtures live at the bottom of `utnetwork_shim.c` under `utnet_test_*` (C threads, no PL/I callbacks). Listeners are nonblocking and polled with a `stop_flag`; **accepted sockets must be explicitly reset to blocking** (`ut_test_set_blocking`) because Winsock `accept` inherits nonblocking mode from a nonblocking listener (verified trap: unguarded inherit caused immediate `WSAEWOULDBLOCK` then RST `10053`). `utnet_test_server_join` sets `stop_flag`, joins the thread, and only then closes the listen fd. Echo sockets carry a 5s `SO_RCVTIMEO` guard against hung tests.
