import axios from 'axios';
const configuredBaseURL=(import.meta.env.VITE_API_URL||'').trim()||'http://127.0.0.1:8000/api/';
const baseURL=configuredBaseURL.replace(/\/+$/,'');
export const api=axios.create({baseURL:`${baseURL}${baseURL.endsWith('/api')?'':'/api'}/`});
let refreshRequest;
function expireSession(){
  sessionStorage.removeItem('access');
  sessionStorage.removeItem('refresh');
  window.dispatchEvent(new Event('velora:auth-expired'));
}
api.interceptors.request.use(config => {
  const path = config.url.split('?')[0];
  const publicPaths = /^(site|categories|products(?:\/\d+(?:\/reviews)?)?|register(?:\/verify)?|password-reset\/(?:request|verify)|login|contact|newsletter)\/$/;
  const token = sessionStorage.getItem('access');
  if (token && !publicPaths.test(path)) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
api.interceptors.response.use(response=>response,async error=>{
  const request=error.config;
  const path=request?.url?.split('?')[0].replace(/^\/+/,'');
  if(error.response?.status!==401||!request||request._retry||path==='login/'||path==='token/refresh/'){
    return Promise.reject(error);
  }
  const refresh=sessionStorage.getItem('refresh');
  if(!refresh){
    expireSession();
    return Promise.reject(error);
  }
  request._retry=true;
  try{
    if(!refreshRequest){
      refreshRequest=axios.post(`${api.defaults.baseURL}token/refresh/`,{refresh})
        .then(({data})=>{
          sessionStorage.setItem('access',data.access);
          if(data.refresh)sessionStorage.setItem('refresh',data.refresh);
          return data.access;
        })
        .finally(()=>{refreshRequest=null});
    }
    const access=await refreshRequest;
    request.headers=request.headers||{};
    request.headers.Authorization=`Bearer ${access}`;
    return api(request);
  }catch(refreshError){
    if([400,401].includes(refreshError.response?.status))expireSession();
    return Promise.reject(refreshError);
  }
});
export const errorText=error=>{
 const data=error.response?.data;
 if(data&&typeof data==='object'){
  const messages=Object.values(data).flatMap(value=>
   (Array.isArray(value)?value:[value]).map(item=>
    typeof item==='string'?item:typeof item?.message==='string'?item.message:'',
   ),
  ).filter(Boolean);
  if(messages.length)return [...new Set(messages)].join(' ');
 }
 if(typeof data==='string'&&data){
  if(error.response?.headers?.['content-type']?.includes('text/html')||/^\s*<(?:!doctype\s+html|html\b)/i.test(data)){
   return 'The server returned an unexpected error. Please try again later.';
  }
  return data;
 }
 return error.message||'Something went wrong. Please try again.';
};
