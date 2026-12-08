# Ut usage guide

Ut is a Qt 3-style procedural API written in PL/I. Applications include generated
headers, link the Ut modules, and call package-level procedures.

## Build

```sh
python3 tools/build.py --check
python3 tools/build.py --examples
```

## Minimal program

<!-- ut-example-source: examples/uobject_basic.pli -->
<!-- ut-example: run -->
```pli
UOBJECT_BASIC: procedure options(MAIN);
  %xinclude gen_utcore_ids;
  %xinclude gen_utcore_api;
  dcl H pointer;

  H = UObject_New(null());
  if H = null() then do;
    put skip list('FAIL uobject_basic: allocation');
    stop;
  end;
  if UObject_Tag(H) ^= UObj_Tag_Object then do;
    put skip list('FAIL uobject_basic: tag');
    stop;
  end;
  call UObject_Delete(H);
  put skip list('PASS uobject_basic');
end UOBJECT_BASIC;
```

## Callbacks

Callbacks are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots. Use
package-level procedures only; nested procedures are not supported.

## Strings

Strings are UTF-8 bytes. `UString_Length` returns bytes, not characters.

## Packaging

Submodules are listed in `packaging/manifests`. Validate them with:

```sh
python3 tools/package.py --check
```
