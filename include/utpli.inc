/* utpli.inc — umbrella include for applications.
   Include it inside a procedure body: %XINCLUDE 'utpli.inc';
   Does not include gen_*_api.inc; callers include those explicitly. */
%XINCLUDE 'gen_pal_ids.inc';
%XINCLUDE 'gen_utcore_ids.inc';
%XINCLUDE 'gen_utcore_types.inc';
%XINCLUDE 'gen_utgui_ids.inc';
%XINCLUDE 'gen_utgui_types.inc';
%XINCLUDE 'gen_utmodelview_ids.inc';
%XINCLUDE 'gen_utmodelview_types.inc';
%XINCLUDE 'gen_utnetwork_ids.inc';
%XINCLUDE 'gen_utnetwork_types.inc';
%XINCLUDE 'gen_utopengl_ids.inc';
%XINCLUDE 'gen_utopengl_types.inc';
%XINCLUDE 'gen_utprint_ids.inc';
%XINCLUDE 'gen_utprint_types.inc';
%XINCLUDE 'gen_utsq_ids.inc';
%XINCLUDE 'gen_utsq_types.inc';
%XINCLUDE 'gen_utwidgets_ids.inc';
%XINCLUDE 'gen_utwidgets_types.inc';
%XINCLUDE 'gen_utxml_ids.inc';
%XINCLUDE 'gen_utxml_types.inc';
