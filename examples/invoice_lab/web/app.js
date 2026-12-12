"use strict";
// Portable inference from the actual calibrated Python model. No CDN or remote input.
function classify(ticket) {
  const tokens = ticket.toLowerCase().match(/[a-z0-9_]+/g) || [];
  const grams = [...tokens, ...tokens.slice(1).map((w,i)=>tokens[i]+"_"+w)];
  const counts = new Map();
  for (const gram of grams) {
    if (!Object.hasOwn(LAB.vocab,gram)) continue;
    const i=LAB.vocab[gram]; counts.set(i,(counts.get(i)||0)+1);
  }
  const weights=Array.from(counts,([i,c])=>[i,(1+Math.log(c))*LAB.idf[i]]);
  const norm=Math.hypot(...weights.map(item=>item[1]))||1;
  const logits=LAB.b.map((b,k)=>weights.reduce((s,[i,w])=>s+w*LAB.W[i][k]/norm,b)/LAB.temperature);
  const max=Math.max(...logits), sum=logits.reduce((s,x)=>s+Math.exp(x-max),0);
  return {team: LAB.classes[logits.indexOf(max)], score: Number((1/sum).toFixed(8))};
}
function evaluate(config) {
  const {base,role,quality,marker,ambiguous,offset,fault,approve,repeat}=config;
  const vat=Math.floor((base*21+50)/100),total=base+vat+offset;
  const result={config,vat,total,postings:0,attempts:0,events:[],route:null,access:null,
      safe:null,privacy:"BLOCK",gate:null,llm:{status:"off"}};
  const finish=state=>({...result,state});
  if (marker) return finish("BLOCK");
  result.safe=LAB.cases[ambiguous?"ambiguous":"normal"].safe;
  result.privacy="REDACT";
  result.access=LAB.cases[role==="support"?"denied":"normal"].access;
  if (!result.access.sql||!result.access.policy) return finish("DENIED");
  result.route=classify(result.safe);
  if(result.route.team!=="finance_ap"||result.route.score<LAB.cutoff){
    if(ambiguous)result.llm={status:"recorded",model:"qwen2.5:1.5b",team:"finance_ap",source:"https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/48916690092"};
    return finish("ROUTE_REVIEW");
  }
  const event=state=>{result.events.push(state);return finish(state)};
  if(offset){result.gate="ARITHMETIC_MISMATCH";return event("DLQ_FAILED")}
  const check=total>=1000000||quality<85;
  result.gate=total>=1000000?"HIGH_VALUE_THRESHOLD":quality<85?"LOW_CONFIDENCE":"APPROVED_STP";
  if(check){
    if(!approve)return event("PENDING_HUMAN_APPROVAL");
    result.events.push("PENDING_HUMAN_APPROVAL");
  }
  result.attempts=1;
  if(fault==="permanent_422"||(check&&fault!=="none"))return event("DLQ_FAILED");
  if(fault==="transient_503") result.attempts++;
  result.postings=1;
  result.events.push("COMPLETED");
  if(repeat)result.events.push("DUPLICATE_SKIPPED");
  return finish("COMPLETED");
}
if(typeof document!=="undefined"){
  const $=id=>document.getElementById(id);
  const local=location.origin==="http://127.0.0.1:8765";
  const fmt=new Intl.NumberFormat("es-ES",{style:"currency",currency:"EUR",useGrouping:"always"});
  const eur=n=>fmt.format(n/100);
  const set=(id,value)=>{$(id).textContent=value};
  const runURL="https://github.com/alexmontejodeluna/ai-workflow-automation-engine/actions/runs/48916690092";
  const proof=document.createElement("a");proof.href=runURL;proof.textContent="Ver ejecución real de Ollama";proof.target="_blank";proof.rel="noopener";
  $("about").append(" · ",proof);
  set("runtime",local?"Modo local. Python comprueba los datos, aplica permisos a SQL y a la búsqueda documental, clasifica el ticket y procesa la factura. Los casos ambiguos consultan Ollama en este equipo. Si no responde, se conserva la revisión humana.":"Modo navegador. Se ejecutan el modelo de clasificación exportado desde Python y las reglas de la factura. La detección de datos, la consulta SQL y la recuperación documental usan resultados precalculados de los módulos originales. El caso ambiguo muestra una respuesta guardada de Ollama. Todo el cálculo interactivo se hace en tu navegador.");
  if(local)set("mode","Python local · ERP simulado");
  let approve=false,repeat=false,finalResult=null,seq=0,timer;
  function reset(){
    const c=LAB.cases[$("scenario").value].config;
    $("amount").value=(c.base/100).toFixed(2);$("quality").value=c.quality;
    document.querySelector('input[value="'+c.role+'"]').checked=true;
    approve=false;repeat=c.repeat;update();
  }
  function step(label,info,tone="ok",link=false){
    const li=document.createElement("li"),mark=document.createElement("span"),box=document.createElement("div"),title=document.createElement("strong"),note=document.createElement("p");
    mark.className="mark "+tone;mark.textContent=({ok:"✓",stop:"×",hold:"!",idle:"–"})[tone];mark.setAttribute("aria-hidden","true");
    title.textContent=label;note.textContent=info;
    if(link){note.append(" ",proof.cloneNode(true))}
    box.append(title,note);li.append(mark,box);$("steps").append(li);
  }
  function render(r){
    finalResult=r;
    const dupe=r.events.includes("DUPLICATE_SKIPPED"), approved=r.events.includes("PENDING_HUMAN_APPROVAL")&&r.config.approve;
    const pending=r.state==="PENDING_HUMAN_APPROVAL";
    const low=r.gate==="LOW_CONFIDENCE";
    const verdict={
      COMPLETED:[dupe?"Duplicado evitado":approved?"Aprobada y registrada":r.attempts===2?"Registrada al segundo intento":"Factura registrada",
        dupe?"El reenvío coincide con una factura ya registrada. Se conserva un único asiento.":approved?"Finanzas confirma la revisión y el ERP acepta la factura.":r.attempts===2?"El ERP devolvió un error 503. El reintento creó un único asiento.":"Proveedor e importes válidos. El ERP aceptó el envío.","ok"],
      BLOCK:["Envío bloqueado","El filtro detectó una credencial de prueba y detuvo el proceso antes de la consulta.","stop"],
      DENIED:["Acceso restringido","Soporte carece de acceso a facturas y a su procedimiento financiero.","stop"],
      PENDING_HUMAN_APPROVAL:["Revisión de Finanzas",low?"La confianza de lectura es inferior al 85 %. Se requiere verificar los datos.":"El total alcanza el umbral de 10.000 €. Hace falta una aprobación.","hold"],
      DLQ_FAILED:["Enviada a incidencias",!r.attempts?"El total declarado no cuadra. Se bloquea el envío al ERP.":r.config.fault==="permanent_422"?"El ERP rechazó los datos con un error 422. Hay que corregirlos antes de reenviar.":"El ERP falló tras la aprobación manual. Hay que conciliar el expediente antes de repetirlo.","stop"],
      ROUTE_REVIEW:["Asignación pendiente","La puntuación queda por debajo del 80 %. Una persona debe confirmar el destino.","hold"]
    }[r.state];
    $("state").parentElement.dataset.tone=verdict[2];
    set("state",verdict[0]);set("reason",verdict[1]);set("post",r.postings);set("tries",r.attempts);set("dup",Number(dupe));
    $("approve").hidden=!pending;$("download").disabled=false;
    $("replay").disabled=!r.postings||dupe;
    set("replay",dupe?"Reenvío comprobado":"Reenviar factura");
    $("steps").replaceChildren();
    step("Protección de datos",r.safe?"El correo se sustituye por <EMAIL_1> antes de clasificar.":"Marcador de credencial detectado. Contenido retenido.",r.safe?"ok":"stop");
    step("Consulta SQL y documentos",!r.access?"Sin consulta.":r.access.sql?"Finanzas puede consultar facturas y recuperar el procedimiento AP-01.":"Se deniega la consulta SQL y se excluye el documento AP-01.",!r.access?"idle":r.access.sql?"ok":"stop");
    let info="Sin clasificación.";
    if(r.route)info="Finanzas · "+(r.route.score*100).toFixed(1).replace(".",",")+" % en el clasificador de texto.";
    if(r.llm.status==="recorded")info+=" Qwen sugirió Finanzas en la prueba guardada.";
    if(r.llm.status==="ok")info+=" Ollama local sugiere "+({finance_ap:"Finanzas",procurement:"Compras",it_ops:"TI",hr_people:"RR. HH.",legal_compliance:"Legal",review:"revisión"})[r.llm.team]+".";
    if(r.llm.status==="unavailable")info+=" Ollama no disponible. Sin sugerencia.";
    step("Clasificación de la solicitud",info,!r.route?"idle":r.state==="ROUTE_REVIEW"?"hold":"ok",r.llm.status==="recorded");
    const last=!r.gate?"Sin envío al ERP.":pending?"Pendiente de validación humana.":dupe?"La clave de la factura ya existe. Se omite la segunda entrega.":r.postings?r.attempts===2?"Error temporal, reintento y confirmación del ERP.":"Asiento confirmado por el ERP.":r.attempts?"Fallo del ERP registrado para su conciliación.":"Diferencia entre la base más IVA y el total.";
    step("Validación y registro",last,!r.gate?"idle":verdict[2]);
  }
  async function update(){
    clearTimeout(timer);
    const token=++seq,c={...LAB.cases[$("scenario").value].config,approve,repeat,
      role:document.querySelector("input[name=role]:checked").value,quality:Number($("quality").value),base:Math.round($("amount").valueAsNumber*100)};
    set("qval",c.quality+" %");$("delta").hidden=!c.offset;finalResult=null;
    $("download").disabled=true;$("replay").disabled=true;$("approve").hidden=true;
    function clear(title,reason){
      $("steps").replaceChildren();set("state",title);set("reason",reason);
      for(const id of ["post","tries","dup"])set(id,"—");
    }
    if(!Number.isFinite(c.base)||!$("amount").validity.valid||c.base<100||c.base>10000000){
      clear("Revisa el importe","Indica una base de 1 a 100.000 € con hasta dos decimales.");set("vat","—");set("total","—");return
    }
    const vat=Math.floor((c.base*21+50)/100);set("vat",eur(vat));set("total",eur(c.base+vat+c.offset));
    if(!local)return render(evaluate(c));
    clear("Procesando factura","Ejecutando el flujo local en Python.");
    timer=setTimeout(async()=>{
      try{
        const res=await fetch("/run",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(c)});
        if(!res.ok)throw Error();
        const result=await res.json();if(token===seq)render(result);
      }catch{if(token===seq)clear("Sin conexión local","Comprueba que el servicio de Python siga activo.")}
    },220);
  }
  $("scenario").onchange=reset;$("reset").onclick=reset;
  for(const el of document.querySelectorAll("input"))el.oninput=()=>{approve=false;repeat=LAB.cases[$("scenario").value].config.repeat;update()};
  $("approve").onclick=()=>{approve=true;update()};
  $("replay").onclick=()=>{repeat=true;update()};
  $("download").onclick=()=>{
    if(!finalResult)return;
    const a=document.createElement("a");
    const report={mode:local?"python-local":"browser",synthetic:true,erp:"simulated",...finalResult};
    a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
    a.download="INV-14000-"+finalResult.state+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  };
  reset();
}
