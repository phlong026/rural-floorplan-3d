import test from 'node:test'
import assert from 'node:assert/strict'
import { buildFloorplanModel } from '../src/modelGeometry.ts'

test('frames, leaves, glass, floors and independent transparency',()=>{
  const spec={height:3000,walls:[
    {id:'outer',a:[0,0],b:[6000,0],thickness:240,openings:[
      {id:'w',type:'window',from:1000,to:2500,sill:900,head:2400},
      {id:'d',type:'door',from:3500,to:4500,sill:0,head:2100}
    ]},
    {id:'inner',a:[3000,0],b:[3000,4000],thickness:120}
  ],rooms:[]}
  const preview={wall_roles:[{wall_id:'outer',role:'exterior'},{wall_id:'inner',role:'interior'}],
    regions:[{id:'L',outline:[[0,0],[6000,0],[6000,2000],[3000,2000],[3000,4000],[0,4000]],holes:[]}]}
  const model=buildFloorplanModel(spec,preview)
  assert.equal(model.stats.doors,1);assert.equal(model.stats.windows,1);assert.equal(model.stats.floors,1)
  assert.ok(model.stats.wallMeshes>2)
  const pane=model.root.getObjectByName('glass-pane'),leaf=model.root.getObjectByName('door-leaf')
  assert.ok(pane&&leaf)
  const outer=model.root.getObjectByName('walls').children[0].children[0]
  const inner=model.root.getObjectByName('walls').children[1].children[0]
  model.setMode('transparent',.2)
  assert.equal(outer.material.opacity,.2);assert.equal(inner.material.opacity,1)
  assert.equal(outer.material.depthWrite,false);assert.equal(leaf.material.opacity,1)
  model.setMode('white',.2)
  assert.equal(outer.material.opacity,1)
  assert.equal(model.root.getObjectByName('floor-region').visible,true)
  assert.equal(model.root.getObjectByName('glass-pane'),pane)
  model.dispose()
})

test('open geometry produces no invented floor',()=>{
  const model=buildFloorplanModel({height:2800,walls:[{id:'a',a:[0,0],b:[5000,0],thickness:240}],rooms:[]},{regions:[],wall_roles:[]})
  assert.equal(model.stats.floors,0);model.dispose()
})
