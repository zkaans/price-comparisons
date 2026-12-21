// Copy into the Vite source tree when wiring the existing components.
const base = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.PROD ? '/api' : 'http://127.0.0.1:8000')).replace(/\/$/, '')
let token = sessionStorage.getItem('pw_token') || ''
let socket: WebSocket | undefined

export const hasToken = () => Boolean(token)

async function request(path: string, method = 'GET', body?: unknown, auth = false) {
  const headers = new Headers()
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  if (auth) headers.set('Authorization', 'Bearer ' + token)
  const response = await fetch(base + path, { method, headers, body: JSON.stringify(body) })
  if (!response.ok) {
    const err = await response.json().catch(() => null)
    throw new Error(err?.detail || response.statusText)
  }
  return response
}
const json = async (path: string, method = 'GET', body?: unknown, auth = false) =>
  (await request(path, method, body, auth)).json()
export const register = (email:string,password:string) => json('/auth/register','POST',{email,password})
export async function login(email:string,password:string) {
  logout()
  token = (await json('/auth/login','POST',{email,password})).access_token
  sessionStorage.setItem('pw_token', token)
  return me()
}
export function logout() { socket?.close(); token = ''; sessionStorage.removeItem('pw_token') }
export const me = () => json('/auth/me','GET',undefined,true)
export const updateMe = (full_name:string) => json('/auth/me','PATCH',{full_name},true)
export const categories = () => json('/categories')
export const search = (filters:Record<string,string>) => json('/products?' + new URLSearchParams(filters))
export const liveSearch = (q:string) => json('/live-search?' + new URLSearchParams({q}))
export const importLiveProduct = (payload:{
  name:string
  category_id?:number
  brand?:string
  image_url?:string|null
  offers:{store:string,price:string,url:string}[]
}) => json('/products/import-live','POST',payload,true)
export const detail = (id:number) => json('/products/' + id)
export const compare = (id:number) => json('/products/' + id + '/prices')
export const history = (id:number,days=30) => json('/products/' + id + '/history?days=' + days)
export const checkout = (items:{listing_id:number,quantity:number}[]) => json('/orders','POST',{items},true)
export const orders = () => json('/orders','GET',undefined,true)
export const getOrder = (id:number) => json('/orders/' + id,'GET',undefined,true)
export const updateStatus = (id:number,status:string) => json('/orders/' + id + '/status','PATCH',{status},true)
export const updateListingPrice = (listing_id:number,new_price:string) => json('/admin/listings/' + listing_id,'PATCH',{new_price},true)
export const createAlert = (product_id:number,target_price:string) => json('/alerts','POST',{product_id,target_price},true)
export const alerts = () => json('/alerts','GET',undefined,true)
export const removeAlert = (id:number) => request('/alerts/' + id,'DELETE',undefined,true)
export function listen(onMessage:(data:unknown)=>void) {
  socket?.close()
  const wsBase = base.startsWith('/')
    ? window.location.origin.replace(/^http/, 'ws') + base
    : base.replace(/^http/, 'ws')
  const ws = new WebSocket(wsBase + '/ws/alerts')
  socket = ws
  ws.onopen = () => ws.send(token)
  ws.onmessage = event => onMessage(JSON.parse(event.data))
  return ws
}
export async function download() {
  const url = URL.createObjectURL(await (await request('/orders/export','GET',undefined,true)).blob())
  const link = document.createElement('a')
  link.href = url
  link.download = 'orders.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}