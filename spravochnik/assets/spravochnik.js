(function(){
'use strict';
var input=document.querySelector('[data-ref-search]');
if(!input)return;
var items=[].slice.call(document.querySelectorAll('[data-ref-item]'));
var count=document.querySelector('[data-ref-count]');
var empty=document.querySelector('[data-ref-empty]');
function filter(){
 var q=input.value.trim().toLocaleLowerCase('ru');
 var shown=0;
 items.forEach(function(el){
  var hay=(el.getAttribute('data-search')||el.textContent).toLocaleLowerCase('ru');
  var ok=!q||hay.indexOf(q)!==-1;
  el.hidden=!ok;
  if(ok)shown++;
 });
 if(count)count.textContent='Найдено: '+shown;
 if(empty)empty.style.display=shown?'none':'block';
 document.querySelectorAll('[data-ref-section]').forEach(function(s){
  s.hidden=!s.querySelector('[data-ref-item]:not([hidden])');
 });
}
input.addEventListener('input',filter);
filter();
})();