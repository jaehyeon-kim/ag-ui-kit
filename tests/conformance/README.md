# Conformance streams

`streams/` holds the 68 conformance streams of the AG-UI 1.0 specification, copied without changes from `spec/1.0/conformance/streams` of [ag-ui-protocol/ag-ui](https://github.com/ag-ui-protocol/ag-ui) at commit `803a026ad70a12842df5f0d99d8b6084c66301ba`. They are under the MIT licence in `streams/LICENSE`.

`test_streams.py` sends each stream through `HttpAgent` as Server-Sent Events and compares the events, the warnings, the messages, the state and the request with what the stream's `expect` says.

The streams were written for the clients of the AG-UI project itself. Their README names what a client of another project may do differently, and `DIFFERENCES` in `test_streams.py` lists each such stream with the reason. The `expectOverrides` in the files describe the .NET client and are not read.
