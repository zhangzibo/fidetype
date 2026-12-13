# Fidetype managed bindings

This local preview contains the .NET Standard 2.0 assembly for
`Fidetype.StreamValidator` and `Fidetype.DecisionTracker`.

Supply the Rust-backed C ABI shared library from the **same checkout** as
the managed binding, built for the application's OS and process architecture.
For Windows x64, place that build's `fidetype_c.dll` beside the consuming
application before using either class. The NuGet package contains only the
managed binding and its documentation. Windows x64 is the tested native
loading path.
