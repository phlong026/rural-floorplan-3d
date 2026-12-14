import test from 'node:test'
import assert from 'node:assert/strict'
import {scaleFromPoints,scaleFromPrint} from '../src/calibration.ts'
test('a drawing dimension line calibrates full-size model',()=>{
  assert.equal(scaleFromPoints([100,200],[900,200],12000),15)
  assert.equal(scaleFromPoints([0,0],[300,400],5000),10)
})
test('print scale requires reliable DPI',()=>{
  assert.ok(Math.abs(scaleFromPrint(100,300)-8.466666666666667)<1e-10)
  assert.ok(Math.abs(scaleFromPrint(1,300)-0.08466666666666667)<1e-10)
  assert.throws(()=>scaleFromPrint(100,0))
  assert.throws(()=>scaleFromPoints([0,0],[0,0],12000))
})
