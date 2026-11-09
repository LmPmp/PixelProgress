// Every supplied layer is a registered 576 × 324 canvas. Never scale layers separately.
export const landscapes = {
  day: { folder: 'Clouds 1', layers: [1, 3, 2, 4], depths: [0, 1, 2, 3] }, // sky, contrail, far clouds, near clouds
  night: { folder: 'nature_6', layers: [1, 3], depths: [0, 3] }, // opaque aurora sky, transparent mountains; 2.png is an alternative sky
};

export function landscapeLayout(width, height, scrollY = 0, reducedMotion = false) {
  // Integer enlargement keeps each original pixel square and equally sized.
  // A 24px minimum margin on all sides exceeds the maximum parallax excursion.
  const scale = Math.max(1, Math.ceil(Math.max((width + 48) / 576, (height + 48) / 324)));
  const sceneWidth = 576 * scale;
  const sceneHeight = 324 * scale;
  const travel = reducedMotion ? 0 : Math.min(600, Math.max(0, scrollY));
  return {
    width: sceneWidth,
    height: sceneHeight,
    left: Math.floor((width - sceneWidth) / 2),
    top: Math.floor((height - sceneHeight) / 2),
    offsets: [0, 0.004, 0.01, 0.02].map(depth => -Math.round(travel * depth / scale) * scale),
  };
}
