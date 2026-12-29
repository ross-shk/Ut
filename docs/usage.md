# Ut usage guide

Ut is a procedural Qt 5-style API written in PL/I. Applications include the
generated headers, link the Ut modules, and call package-level procedures.
Each module generates `<module>_ids.inc`, `<module>_api.inc`, and
`<module>_types.inc`. Files under `src/*/gen_*.pli` are internal implementation
sources, not public headers.

## Build

`pli` must be on `PATH` or set through `PLI_BIN`. To syntax-check every module
and build the examples with the headless backend:

```sh
python3 tools/build.py --backend headless --check
python3 tools/build.py --backend headless --examples
```

## Minimal program

This program creates one object, checks its tag, and deletes it. All calls run
against the headless backend without opening a window.

<!-- ut-example-source: examples/uobject_basic.pli -->
<!-- ut-example: run -->
```pli
 uobject_basic: procedure options(main);
 %xinclude utcore_ids;
 %xinclude utcore_api;
  dcl object_handle pointer;

  /* Create a root object and check allocation before using it. */
  object_handle = UObject_New(null());
  if object_handle = null() then do;
    put skip list('FAIL uobject_basic: allocation');
    stop;
  end;
  if UObject_Tag(object_handle) ^= UObj_Tag_Object then do;
    put skip list('FAIL uobject_basic: tag');
    stop;
  end;
  call UObject_Delete(object_handle);
  put skip list('PASS uobject_basic');
 end uobject_basic;
```

## Callbacks

`UObject_Connect(sender, signal_id, receiver, callback)` connects a signal to a
callback. Callbacks have type `ENTRY(POINTER, POINTER, POINTER) VARIABLE` and
must be package-level procedures, not nested procedures. Each signal's `args`
pointer layout and ID constant are documented in the generated module
reference (for example, `UObject_Sig_Destroyed` in the
[utcore reference](api/utcore.md)).

## Strings

Strings are UTF-8 byte sequences. `UString_Length` returns the byte count, not
the character count, so multi-byte characters take more than one unit of
length and string offsets can land inside a character.

## Packaging

Each submodule has a manifest in `packaging/manifests`. To check version
mapping and dependency coverage:

```sh
python3 tools/package.py --check
```
