export const I=()=>new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
export function mul(a,b){const c=new Float32Array(16);for(let j=0;j<4;j++)for(let i=0;i<4;i++)c[4*j+i]=a[i]*b[4*j]+a[4+i]*b[4*j+1]+a[8+i]*b[4*j+2]+a[12+i]*b[4*j+3];return c;}
export function trs(t=[0,0,0],q=[0,0,0,1],s=[1,1,1]){let [x,y,z,w]=q,[a,b,c]=s;return new Float32Array([(1-2*y*y-2*z*z)*a,(2*x*y+2*z*w)*a,(2*x*z-2*y*w)*a,0,(2*x*y-2*z*w)*b,(1-2*x*x-2*z*z)*b,(2*y*z+2*x*w)*b,0,(2*x*z+2*y*w)*c,(2*y*z-2*x*w)*c,(1-2*x*x-2*y*y)*c,0,...t,1]);}
export const mix=(a,b,k)=>a.map((x,i)=>x+(b[i]-x)*k);
export const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
export function slerp(a,b,k){let d=a.reduce((s,x,i)=>s+x*b[i],0);if(d<0){b=b.map(x=>-x);d=-d;}let v;if(d>.9995)v=mix(a,b,k);else{const t=Math.acos(Math.min(1,d)),s=Math.sin(t);v=a.map((x,i)=>(Math.sin((1-k)*t)*x+Math.sin(k*t)*b[i])/s);}const l=Math.hypot(...v);return v.map(x=>x/l);}
export const yaw=q=>[0,Math.sin(q/2),0,Math.cos(q/2)];
const norm=v=>{let n=Math.hypot(...v);return v.map(x=>x/n);};const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
export function look(eye,target){const z=norm(eye.map((x,i)=>x-target[i])),x=norm(cross([0,1,0],z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1]);}
export function ortho(w,h){return new Float32Array([2/w,0,0,0,0,2/h,0,0,0,0,-2/199.9,0,0,0,-200.1/199.9,1]);}
export function project(m,p){return [0,1,2,3].map(i=>m[i]*p[0]+m[i+4]*p[1]+m[i+8]*p[2]+m[i+12]);}
