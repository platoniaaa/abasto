import type { components } from "../api/esquema";

/** `GET /api/v1/empresa/eliminacion`: el borrado de la empresa, sus plazos y la revisión para pedirlo o cancelarlo. */
export type Eliminacion = components["schemas"]["EliminacionSalida"];
