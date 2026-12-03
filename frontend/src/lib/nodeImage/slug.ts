/** File names for the exported pictures. */

/** File name for the export: NFD splits the accents off so they can be dropped
 *  on their own — left in, the separator filter would turn each one into a
 *  hyphen and cut every accented word in half. */
export function slug(label: string) {
  return label
    .normalize("NFD")
    .replace(/\p{M}+/gu, "")
    .replace(/đ/gi, "d")
    .replace(/[^a-zA-Z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .toLowerCase();
}
