export interface OpeningSpec {
  id?: string
  type: 'door' | 'window' | 'hole'
  from: number
  to: number
  sill?: number
  head?: number
  confidence?: 'heuristic' | 'reviewed' | 'unknown'
}

export interface WallSpec {
  id: string
  a: [number, number]
  b: [number, number]
  thickness: number
  height?: number
  bearing?: boolean
  bearing_status?: 'color_heuristic' | 'thickness_guess' | 'unknown' | 'reviewed'
  bearingFrom?: 'drawing' | 'inferred' | 'unknown'
  status?: 'new' | 'existing'
  flush?: 'N' | 'S' | 'E' | 'W' | 'C'
  openings?: OpeningSpec[]
}

export interface RoomSpec {
  id: string
  name: string
  at: [number, number]
  area?: number
}

export interface HouseSpec {
  version: 1
  name: string
  units: 'mm'
  height: number
  walls: WallSpec[]
  rooms: RoomSpec[]
}

export const demoHouse: HouseSpec = {
  version: 1,
  name: '乡墅示例户型',
  units: 'mm',
  height: 3000,
  walls: [
    { id: 'north', a: [0, 0], b: [9000, 0], thickness: 240, openings: [{ id: 'nw', type: 'window', from: 1700, to: 3500, sill: 900, head: 2400 }] },
    { id: 'east', a: [9000, 0], b: [9000, 7000], thickness: 240, openings: [{ id: 'ed', type: 'door', from: 900, to: 1900, head: 2200 }] },
    { id: 'south', a: [9000, 7000], b: [0, 7000], thickness: 240, openings: [{ id: 'sw', type: 'window', from: 2500, to: 4300, sill: 900, head: 2400 }] },
    { id: 'west', a: [0, 7000], b: [0, 0], thickness: 240, openings: [{ id: 'wd', type: 'door', from: 900, to: 1800, head: 2200 }] },
    { id: 'partition-1', a: [4200, 0], b: [4200, 4800], thickness: 120, openings: [{ id: 'p1d', type: 'door', from: 1800, to: 2700, head: 2100 }] },
    { id: 'partition-2', a: [4200, 4800], b: [9000, 4800], thickness: 120, openings: [{ id: 'p2d', type: 'hole', from: 1400, to: 2400, head: 2100 }] },
  ],
  rooms: [
    { id: 'living', name: '客厅', at: [2100, 2500] },
    { id: 'bedroom', name: '卧室', at: [6500, 2500] },
    { id: 'dining', name: '餐厅', at: [6500, 5900] },
    { id: 'kitchen', name: '厨房', at: [2100, 5900] },
  ],
}
