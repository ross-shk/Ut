/* utpli.inc — umbrella include for applications.
   Include it inside a PROCEDURE body: %XINCLUDE 'utpli.inc';
   Does not include gen_*_api.inc; callers include those explicitly. */
%XINCLUDE 'gen_pal_ids.inc';
%XINCLUDE 'gen_utcore_ids.inc';
%XINCLUDE 'gen_utcore_types.inc';
