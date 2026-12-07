# Ut usage guide

Ut is a Qt 3-style procedural API written in PL/I. Applications include generated
headers, link the Ut modules, and call package-level procedures.

## Build

```sh
python3 tools/build.py --check
python3 tools/build.py --examples
```

## Minimal program

```pli
hello: procedure options(MAIN);
  %xinclude 'gen_utcore_ids.inc';
  %xinclude 'gen_utcore_api.inc';

  dcl APP pointer;
  dcl UAPPLICATION_NEW entry(pointer) returns(pointer) external;
  dcl UAPPLICATION_EXEC entry(pointer) returns(fixed bin(31)) external;
  dcl UAPPLICATION_DELETE entry(pointer) external;

  APP = uapplication_new(null());
  call uapplication_exec(APP);
  call uapplication_delete(APP);
end hello;
```

## Callbacks

Callbacks are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots. Use
package-level procedures only; nested procedures are not supported.

## Strings

Strings are UTF-8 bytes. `USTRING_LENGTH` returns bytes, not characters.

## Packaging

Submodules are listed in `packaging/manifests`. Validate them with:

```sh
python3 tools/package.py --check
```
