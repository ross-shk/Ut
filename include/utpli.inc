 /* utpli.inc — umbrella include for applications.
    Include it inside a procedure body: %xinclude utpli;
    Does not include gen_*_api.inc; callers include those explicitly. */



 %xinclude gen_pal_ids;
 %xinclude gen_utcore_ids;
 %xinclude gen_utcore_types;
 %xinclude gen_utgui_ids;
 %xinclude gen_utgui_types;
 %xinclude gen_utmodelview_ids;
 %xinclude gen_utmodelview_types;
 %xinclude gen_utnetwork_ids;
 %xinclude gen_utnetwork_types;
 %xinclude gen_utopengl_ids;
 %xinclude gen_utopengl_types;
 %xinclude gen_utprint_ids;
 %xinclude gen_utprint_types;
 %xinclude gen_utsq_ids;
 %xinclude gen_utsq_types;
 %xinclude gen_utwidgets_ids;
 %xinclude gen_utwidgets_types;
 %xinclude gen_utxml_ids;
 %xinclude gen_utxml_types;
