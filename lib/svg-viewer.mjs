export function fittedSvgWidth(asset, viewportWidth, viewportHeight, zoom = 1, fitWidth = false) {
  if (!asset || asset.width <= 0 || asset.height <= 0) return 0

  if (fitWidth) {
    // P1 reading mode scrolls vertically; question height must not shrink text.
    return Math.round(Math.min(viewportWidth, asset.width * 1.5) * zoom)
  }

  const availableWidth = Math.max(160, viewportWidth - 56)
  // Keep room for the site chrome while using more of the available exam-reading space.
  const availableHeight = Math.max(220, viewportHeight - 250)
  const scale = Math.min(1, availableWidth / asset.width, availableHeight / asset.height)
  // A more generous reading scale helps with small source crops. Keep phone
  // layouts inside the viewport, while allowing vertical scrolling at higher zoom.
  const screenWidthLimit = Math.max(160, viewportWidth - 32)
  const scaledWidth = asset.width * scale * zoom
  return Math.round(zoom <= 1 ? Math.min(screenWidthLimit, scaledWidth) : scaledWidth)
}
