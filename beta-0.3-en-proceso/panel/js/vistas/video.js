import { montarTrafico } from "../trafico.js";
export async function render(main,ctx){
  const root=document.createElement("div");root.className="tf-root";main.append(root);
  await montarTrafico(root,{video:true,alSalir:fn=>ctx.alSalir(fn),fuente:sim=>ctx.fuente(sim)});
}
