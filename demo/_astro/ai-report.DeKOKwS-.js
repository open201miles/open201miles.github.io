import{a as e,d as t,i as n,u as r}from"./workspace-copy.DItPRb10.js";function i(i){let a=i.querySelector(`[data-report-text]`),o=i.querySelector(`[data-report-status]`);return i.querySelector(`[data-report-copy]`).addEventListener(`click`,async()=>{try{await navigator.clipboard.writeText(a.value),t(o,`Kopiert.`)}catch{a.select(),t(o,`Der Text ist markiert. Kopiere ihn mit Strg+C.`)}}),t=>{let s=r(),c=e(n(`Meldung zu einer KI-Antwort in mile201`,`Report an AI response in mile201`,s))+`

`+e(n(`Was ist daran unpassend?`,`What was inappropriate?`,s))+`
`;a.value=c+`

`+e(n(`Antwort des Modells:`,`Model response:`,s))+`
`+t,o.textContent=``,i.showModal(),a.setSelectionRange(c.length,c.length),a.scrollTop=0}}function a(e){return e.split(/^(?=--- .+ · \d{4}-\d\d-\d\d \d\d:\d\d UTC ---$)/m).filter(e=>/^--- .+ UTC ---\r?\n(?!Blockiert: )/.test(e)).join(``).trim()}export{i as n,a as t};