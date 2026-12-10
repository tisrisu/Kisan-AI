/** Turns an error from the API client into text for the farmer. */
export function errorText(error, t) {
  if (error?.status === 0) return t("err_offline");
  if (error?.status === 503) return t("err_model_down");
  return error?.message || t("err_generic");
}
