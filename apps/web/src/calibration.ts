export type Point = [number, number]
export const RATIOS = [1, 10, 20, 25, 50, 100, 200] as const

function checkedScale(value: number) {
  if (!Number.isFinite(value) || value < 0.01 || value > 100) {
    throw new Error('换算比例超出识别范围，请核对尺寸或图像分辨率。')
  }
  return value
}

export function scaleFromPoints(a: Point, b: Point, actualMm: number) {
  const distance = Math.hypot(b[0]-a[0], b[1]-a[1])
  if (distance < 5 || !Number.isFinite(actualMm) || actualMm <= 0) {
    throw new Error('请选择间距足够的两个端点，并输入正确的实际长度。')
  }
  return checkedScale(actualMm / distance)
}

export function scaleFromPrint(ratio: number, dpi: number) {
  if (!Number.isFinite(ratio) || ratio <= 0 || !Number.isFinite(dpi) || dpi < 36 || dpi > 1200) {
    throw new Error('请填写原始图纸可信的 DPI（36–1200）及比例。')
  }
  return checkedScale(25.4 * ratio / dpi)
}
