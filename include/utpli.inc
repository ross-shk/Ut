 /* utpli.inc — umbrella include for applications.
    Include it inside a procedure body: %xinclude utpli;
    Does not include <module>_api.inc; callers include those
    explicitly. */



 %xinclude pal_ids;
 %xinclude utcore_ids;
 %xinclude utcore_types;
 %xinclude utgui_ids;
 %xinclude utgui_types;
 %xinclude utmodelview_ids;
 %xinclude utmodelview_types;
 %xinclude utnetwork_ids;
 %xinclude utnetwork_types;
 %xinclude utopengl_ids;
 %xinclude utopengl_types;
 %xinclude utprint_ids;
 %xinclude utprint_types;
 %xinclude utsq_ids;
 %xinclude utsq_types;
 %xinclude utwidgets_ids;
 %xinclude utwidgets_types;
 %xinclude utxml_ids;
 %xinclude utxml_types;
