import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const dir=mkdtempSync(join(tmpdir(),'floorplan-test-')),png=join(dir,'plan.png')
let browser
try {
  execFileSync('python',['-c',
    "import sys; from PIL import Image, ImageDraw; im=Image.new('RGB',(1200,900),'white'); d=ImageDraw.Draw(im); d.rectangle((150,120,1050,780),fill=(35,35,35)); d.rectangle((170,140,1030,760),fill='white'); d.rectangle((580,140,598,760),fill=(35,35,35)); im.save(sys.argv[1])",png])
  browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']})
  const page=await browser.newPage({viewport:{width:1280,height:850}})
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  await page.goto('http://127.0.0.1:5173')
  const pending=page.waitForResponse(r=>r.url().endsWith('/api/v1/recognitions')&&r.request().method()==='POST',{timeout:90000})
  await page.locator('input[type=file]').setInputFiles(png)
  await page.getByTestId('calibration-image').waitFor()
  await page.getByLabel('尺寸匹配方式').selectOption('estimate')
  await page.getByRole('button',{name:'③ 生成透明 3D',exact:true}).click()
  const response=await pending,data=await response.json()
  assert.equal(response.status(),201,JSON.stringify(data).slice(0,500))
  assert.equal(data.recognition.scale_status,'estimated_preview')
  await page.locator('[data-testid=viewport][data-rendered=true] canvas').waitFor({state:'visible',timeout:20000})
  const view=page.getByTestId('viewport')
  assert.ok(Number(await view.getAttribute('data-wall-meshes'))>0)
  assert.equal(await view.getAttribute('data-exterior-opacity'),'0.28')
  await page.getByRole('button',{name:'白模',exact:true}).click()
  await page.waitForFunction(()=>document.querySelector('[data-testid=viewport]')?.dataset.exteriorOpacity==='1')
  await page.getByRole('button',{name:'透明穿透',exact:true}).click()
  const slider=page.getByLabel('外墙不透明度',{exact:true})
  await slider.focus();await slider.press('Home')
  await page.waitForFunction(()=>document.querySelector('[data-testid=viewport]')?.dataset.exteriorOpacity==='0')
  await slider.press('End')
  await page.waitForFunction(()=>document.querySelector('[data-testid=viewport]')?.dataset.exteriorOpacity==='1')
  const box=await view.boundingBox();assert.ok(box)
  await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down()
  await page.mouse.move(box.x+box.width/2+100,box.y+box.height/2+35,{steps:8});await page.mouse.up()
  await page.mouse.wheel(0,-300)
  await page.getByRole('button',{name:'重置视角'}).click()
  assert.deepEqual(errors,[])
  assert.equal(await view.getAttribute('data-rendered'),'true')
  await page.getByRole('button',{name:'重新匹配尺寸',exact:true}).click()
  await page.getByLabel('尺寸匹配方式').selectOption('points')
  const image=page.getByTestId('calibration-image')
  const rect=await image.boundingBox();assert.ok(rect)
  await page.mouse.click(rect.x+rect.width*.125,rect.y+rect.height*.133333)
  await page.mouse.click(rect.x+rect.width*.875,rect.y+rect.height*.133333)
  await page.getByLabel('实际长度（mm）').fill('12000')
  const calibrated=page.waitForResponse(r=>r.url().endsWith('/api/v1/recognitions')&&r.request().method()==='POST',{timeout:90000})
  await page.getByRole('button',{name:'③ 生成透明 3D',exact:true}).click()
  const calibratedResponse=await calibrated, calibratedData=await calibratedResponse.json()
  assert.equal(calibratedResponse.status(),201,JSON.stringify(calibratedData).slice(0,500))
  assert.equal(calibratedData.recognition.scale_status,'user_calibrated')
  await page.locator('[data-testid=viewport][data-rendered=true] canvas').waitFor({state:'visible',timeout:20000})
  assert.deepEqual(errors,[])
  console.log('Real API upload, point calibration, WebGL initialization, display mode and opacity smoke passed')
} finally {
  await browser?.close()
  rmSync(dir,{recursive:true,force:true})
}
