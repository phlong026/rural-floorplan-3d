import type { HouseSpec } from './houseSpec'

export type WallRole = 'exterior' | 'interior' | 'unknown'
export type Point = [number, number]
export interface PreviewGeometry {
  version: 1
  regions: {
    id: string
    outline: Point[]
    holes: Point[][]
    at: Point
    label: string
    label_source: 'drawing_label' | 'unnamed_region'
    area_m2_estimate: number
  }[]
  wall_roles: { wall_id: string; role: WallRole }[]
  roof: 'not_modeled'
  warnings: string[]
}
export interface RecognitionResult {
  id: string
  status: 'needs_review' | 'confirmed'
  house_spec: HouseSpec
  preview_geometry: PreviewGeometry
  recognition: { scale_status?: string; scale_source?: string }
  warnings: string[]
  artifacts: { overlay?: string }
}
