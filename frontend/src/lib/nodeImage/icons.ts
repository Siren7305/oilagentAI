/**
 * The last pass: SVG icons.
 *
 * Icons are drawn by the SVG renderer, not by any style the passes above can
 * read, so each one is cloned into a standalone document and drawn as an
 * image. Geometry is collected synchronously; only the loading is deferred.
 */

interface IconJob {
  markup: string;
  box: DOMRect;
  alpha: number;
}

/**
 * Icons are drawn by the SVG renderer, not by any style the passes above can
 * read, so each one is cloned into a standalone document and drawn as an
 * image. Collecting the geometry here keeps every measurement synchronous;
 * only the loading is deferred.
 */
export function collectIcons(root: HTMLElement, alphas: Map<Element, number>): IconJob[] {
  const jobs: IconJob[] = [];
  for (const svg of Array.from(root.querySelectorAll("svg"))) {
    const alpha = alphas.get(svg);
    if (alpha == null || alpha === 0) continue;
    const box = svg.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    const clone = svg.cloneNode(true) as SVGElement;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(box.width));
    clone.setAttribute("height", String(box.height));
    // Lucide strokes with currentColor, which means nothing once the icon is
    // on its own: the inherited colour is written onto the copy instead.
    clone.setAttribute("color", getComputedStyle(svg).color);
    jobs.push({ markup: new XMLSerializer().serializeToString(clone), box, alpha });
  }
  return jobs;
}

/** An icon that will not load must not hold the download back. */
function loadIcon(markup: string) {
  return new Promise<HTMLImageElement | null>((resolve) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(markup)}`;
  });
}

export async function paintIcons(ctx: CanvasRenderingContext2D, jobs: IconJob[], offsetX: number, offsetY: number) {
  const images = await Promise.all(jobs.map((job) => loadIcon(job.markup)));
  for (const [index, image] of images.entries()) {
    if (!image) continue;
    const { box, alpha } = jobs[index];
    ctx.globalAlpha = alpha;
    ctx.drawImage(image, box.left + offsetX, box.top + offsetY, box.width, box.height);
  }
  ctx.globalAlpha = 1;
}
