 /* utpli.inc — umbrella include for applications.
    Include it inside a procedure body: %xinclude 'utpli.inc';
    Does not include gen_*_api.inc; callers include those explicitly. */
 %xinclude 'gen_pal_ids.inc';
 %xinclude 'gen_utcore_ids.inc';
 %xinclude 'gen_utcore_types.inc';
 %xinclude 'gen_utgui_ids.inc';
 %xinclude 'gen_utgui_types.inc';
 %xinclude 'gen_utmodelview_ids.inc';
 %xinclude 'gen_utmodelview_types.inc';
 %xinclude 'gen_utnetwork_ids.inc';
 %xinclude 'gen_utnetwork_types.inc';
 %xinclude 'gen_utopengl_ids.inc';
 %xinclude 'gen_utopengl_types.inc';
 %xinclude 'gen_utprint_ids.inc';
 %xinclude 'gen_utprint_types.inc';
 %xinclude 'gen_utsq_ids.inc';
 %xinclude 'gen_utsq_types.inc';
 %xinclude 'gen_utwidgets_ids.inc';
 %xinclude 'gen_utwidgets_types.inc';
 %xinclude 'gen_utxml_ids.inc';
 %xinclude 'gen_utxml_types.inc';
