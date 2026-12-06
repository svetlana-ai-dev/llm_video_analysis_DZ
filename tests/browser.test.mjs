import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFile } from 'node:fs/promises';
const code = await readFile('app/static/app.js', 'utf8');
function browser(storage, fetchImpl) {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, {textContent:'', hidden:true, disabled:false, children:[], replaceChildren(){this.children=[];}, append(child){this.children.push(child);}, addEventListener(type, fn){this[type]=fn;}});
    return elements.get(id);
  }
  element('form').elements = {url: {value:''}};
  const document = {querySelector: selector => element(selector.slice(1)), getElementById: element, createElement: () => ({textContent:''})};
  vm.runInNewContext(code, {document, localStorage:storage, fetch:fetchImpl, console});
  return {element, submit: () => element('form').submit({preventDefault(){}})};
}
test('saves actual response, restores on reload without API, reuses same link', async () => {
  const values = new Map();
  const storage = {getItem:k=>values.get(k) || null, setItem:(k,v)=>values.set(k,v)};
  let calls = 0;
  const response = {transcript:'Текст ответа API', notes:{content:'Содержание ответа', decisions:[], tasks:[], open_questions:[]}, message:null};
  const fetchImpl = async () => {calls++; return {ok:true, json:async()=>response};};
  const first = browser(storage, fetchImpl);
  assert.equal(first.element('result').hidden, true);
  first.element('form').elements.url.value = 'https://example.com/video.mp4';
  await first.submit();
  assert.equal(calls, 1);
  const reloaded = browser(storage, fetchImpl);
  assert.equal(reloaded.element('transcript').textContent, response.transcript);
  assert.equal(reloaded.element('content').textContent, response.notes.content);
  await reloaded.submit();
  assert.equal(calls, 1);
});
test('storage failure keeps result visible and explains lack of persistence', async () => {
  const storage = {getItem:()=>null,setItem:()=>{throw new Error('quota');}};
  const page = browser(storage, async()=>({ok:true,json:async()=>({transcript:'Результат', notes:null, message:'Конспект не получен'})}));
  page.element('form').elements.url.value = 'https://example.com/other.mp4';
  await page.submit();
  assert.equal(page.element('transcript').textContent, 'Результат');
  assert.match(page.element('status').textContent, /запретил сохранение/);
});
