function e(e,t){customElements.get(e)||customElements.define(e,t)}var t=globalThis,n=t.ShadowRoot&&(t.ShadyCSS===void 0||t.ShadyCSS.nativeShadow)&&`adoptedStyleSheets`in Document.prototype&&`replace`in CSSStyleSheet.prototype,r=Symbol(),i=/* @__PURE__ */ new WeakMap,a=class{constructor(e,t,n){if(this._$cssResult$=!0,n!==r)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,t=this.t;if(n&&e===void 0){let n=t!==void 0&&t.length===1;n&&(e=i.get(t)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),n&&i.set(t,e))}return e}toString(){return this.cssText}},o=e=>new a(typeof e==`string`?e:e+``,void 0,r),s=(e,...t)=>new a(e.length===1?e[0]:t.reduce((t,n,r)=>t+(e=>{if(!0===e._$cssResult$)return e.cssText;if(typeof e==`number`)return e;throw Error(`Value passed to 'css' function must be a 'css' function result: `+e+`. Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.`)})(n)+e[r+1],e[0]),e,r),c=(e,r)=>{if(n)e.adoptedStyleSheets=r.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let n of r){let r=document.createElement(`style`),i=t.litNonce;i!==void 0&&r.setAttribute(`nonce`,i),r.textContent=n.cssText,e.appendChild(r)}},l=n?e=>e:e=>e instanceof CSSStyleSheet?(e=>{let t=``;for(let n of e.cssRules)t+=n.cssText;return o(t)})(e):e,{is:u,defineProperty:d,getOwnPropertyDescriptor:f,getOwnPropertyNames:p,getOwnPropertySymbols:m,getPrototypeOf:ee}=Object,te=globalThis,ne=te.trustedTypes,re=ne?ne.emptyScript:``,ie=te.reactiveElementPolyfillSupport,h=(e,t)=>e,ae={toAttribute(e,t){switch(t){case Boolean:e=e?re:null;break;case Object:case Array:e=e==null?e:JSON.stringify(e)}return e},fromAttribute(e,t){let n=e;switch(t){case Boolean:n=e!==null;break;case Number:n=e===null?null:Number(e);break;case Object:case Array:try{n=JSON.parse(e)}catch{n=null}}return n}},oe=(e,t)=>!u(e,t),se={attribute:!0,type:String,converter:ae,reflect:!1,useDefault:!1,hasChanged:oe};Symbol.metadata??=Symbol(`metadata`),te.litPropertyMetadata??=/* @__PURE__ */ new WeakMap;var g=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=se){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let n=Symbol(),r=this.getPropertyDescriptor(e,n,t);r!==void 0&&d(this.prototype,e,r)}}static getPropertyDescriptor(e,t,n){let{get:r,set:i}=f(this.prototype,e)??{get(){return this[t]},set(e){this[t]=e}};return{get:r,set(t){let a=r?.call(this);i?.call(this,t),this.requestUpdate(e,a,n)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??se}static _$Ei(){if(this.hasOwnProperty(h(`elementProperties`)))return;let e=ee(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(h(`finalized`)))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(h(`properties`))){let e=this.properties,t=[...p(e),...m(e)];for(let n of t)this.createProperty(n,e[n])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[e,n]of t)this.elementProperties.set(e,n)}this._$Eh=/* @__PURE__ */ new Map;for(let[e,t]of this.elementProperties){let n=this._$Eu(e,t);n!==void 0&&this._$Eh.set(n,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let n=new Set(e.flat(1/0).reverse());for(let e of n)t.unshift(l(e))}else e!==void 0&&t.push(l(e));return t}static _$Eu(e,t){let n=t.attribute;return!1===n?void 0:typeof n==`string`?n:typeof e==`string`?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=/* @__PURE__ */ new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=/* @__PURE__ */ new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=/* @__PURE__ */ new Map,t=this.constructor.elementProperties;for(let n of t.keys())this.hasOwnProperty(n)&&(e.set(n,this[n]),delete this[n]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return c(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,n){this._$AK(e,n)}_$ET(e,t){let n=this.constructor.elementProperties.get(e),r=this.constructor._$Eu(e,n);if(r!==void 0&&!0===n.reflect){let i=(n.converter?.toAttribute===void 0?ae:n.converter).toAttribute(t,n.type);this._$Em=e,i==null?this.removeAttribute(r):this.setAttribute(r,i),this._$Em=null}}_$AK(e,t){let n=this.constructor,r=n._$Eh.get(e);if(r!==void 0&&this._$Em!==r){let e=n.getPropertyOptions(r),i=typeof e.converter==`function`?{fromAttribute:e.converter}:e.converter?.fromAttribute===void 0?ae:e.converter;this._$Em=r;let a=i.fromAttribute(t,e.type);this[r]=a??this._$Ej?.get(r)??a,this._$Em=null}}requestUpdate(e,t,n,r=!1,i){if(e!==void 0){let a=this.constructor;if(!1===r&&(i=this[e]),n??=a.getPropertyOptions(e),!((n.hasChanged??oe)(i,t)||n.useDefault&&n.reflect&&i===this._$Ej?.get(e)&&!this.hasAttribute(a._$Eu(e,n))))return;this.C(e,t,n)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(e,t,{useDefault:n,reflect:r,wrapped:i},a){n&&!(this._$Ej??=/* @__PURE__ */ new Map).has(e)&&(this._$Ej.set(e,a??t??this[e]),!0!==i||a!==void 0)||(this._$AL.has(e)||(this.hasUpdated||n||(t=void 0),this._$AL.set(e,t)),!0===r&&this._$Em!==e&&(this._$Eq??=/* @__PURE__ */ new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[e,t]of this._$Ep)this[e]=t;this._$Ep=void 0}let e=this.constructor.elementProperties;if(e.size>0)for(let[t,n]of e){let{wrapped:e}=n,r=this[t];!0!==e||this._$AL.has(t)||r===void 0||this.C(t,void 0,n,r)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(e=>e.hostUpdate?.()),this.update(t)):this._$EM()}catch(t){throw e=!1,this._$EM(),t}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=/* @__PURE__ */ new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(e){}firstUpdated(e){}};g.elementStyles=[],g.shadowRootOptions={mode:`open`},g[h(`elementProperties`)]=/* @__PURE__ */ new Map,g[h(`finalized`)]=/* @__PURE__ */ new Map,ie?.({ReactiveElement:g}),(te.reactiveElementVersions??=[]).push(`2.1.2`);var ce={attribute:!0,type:String,converter:ae,reflect:!1,hasChanged:oe},le=(e=ce,t,n)=>{let{kind:r,metadata:i}=n,a=globalThis.litPropertyMetadata.get(i);if(a===void 0&&globalThis.litPropertyMetadata.set(i,a=/* @__PURE__ */ new Map),r===`setter`&&((e=Object.create(e)).wrapped=!0),a.set(n.name,e),r===`accessor`){let{name:r}=n;return{set(n){let i=t.get.call(this);t.set.call(this,n),this.requestUpdate(r,i,e,!0,n)},init(t){return t!==void 0&&this.C(r,void 0,e,t),t}}}if(r===`setter`){let{name:r}=n;return function(n){let i=this[r];t.call(this,n),this.requestUpdate(r,i,e,!0,n)}}throw Error(`Unsupported decorator location: `+r)};function _(e){return(t,n)=>typeof n==`object`?le(e,t,n):((e,t,n)=>{let r=t.hasOwnProperty(n);return t.constructor.createProperty(n,e),r?Object.getOwnPropertyDescriptor(t,n):void 0})(e,t,n)}function v(e){return _({...e,state:!0,attribute:!1})}var ue=globalThis,de=e=>e,fe=ue.trustedTypes,pe=fe?fe.createPolicy(`lit-html`,{createHTML:e=>e}):void 0,me=`$lit$`,y=`lit$${Math.random().toFixed(9).slice(2)}$`,he=`?`+y,ge=`<${he}>`,b=document,_e=()=>b.createComment(``),ve=e=>e===null||typeof e!=`object`&&typeof e!=`function`,ye=Array.isArray,be=e=>ye(e)||typeof e?.[Symbol.iterator]==`function`,xe=`[ 	
\f\r]`,x=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Se=/-->/g,Ce=/>/g,S=RegExp(`>|${xe}(?:([^\\s"'>=/]+)(${xe}*=${xe}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,`g`),we=/'/g,Te=/"/g,Ee=/^(?:script|style|textarea|title)$/i,C=(e=>(t,...n)=>({_$litType$:e,strings:t,values:n}))(1),w=Symbol.for(`lit-noChange`),T=Symbol.for(`lit-nothing`),De=/* @__PURE__ */ new WeakMap,E=b.createTreeWalker(b,129);function Oe(e,t){if(!ye(e)||!e.hasOwnProperty(`raw`))throw Error(`invalid template strings array`);return pe===void 0?t:pe.createHTML(t)}var ke=(e,t)=>{let n=e.length-1,r=[],i,a=t===2?`<svg>`:t===3?`<math>`:``,o=x;for(let t=0;t<n;t++){let n=e[t],s,c,l=-1,u=0;for(;u<n.length&&(o.lastIndex=u,c=o.exec(n),c!==null);)u=o.lastIndex,o===x?c[1]===`!--`?o=Se:c[1]===void 0?c[2]===void 0?c[3]!==void 0&&(o=S):(Ee.test(c[2])&&(i=RegExp(`</`+c[2],`g`)),o=S):o=Ce:o===S?c[0]===`>`?(o=i??x,l=-1):c[1]===void 0?l=-2:(l=o.lastIndex-c[2].length,s=c[1],o=c[3]===void 0?S:c[3]===`"`?Te:we):o===Te||o===we?o=S:o===Se||o===Ce?o=x:(o=S,i=void 0);let d=o===S&&e[t+1].startsWith(`/>`)?` `:``;a+=o===x?n+ge:l>=0?(r.push(s),n.slice(0,l)+me+n.slice(l)+y+d):n+y+(l===-2?t:d)}return[Oe(e,a+(e[n]||`<?>`)+(t===2?`</svg>`:t===3?`</math>`:``)),r]},Ae=class e{constructor({strings:t,_$litType$:n},r){let i;this.parts=[];let a=0,o=0,s=t.length-1,c=this.parts,[l,u]=ke(t,n);if(this.el=e.createElement(l,r),E.currentNode=this.el.content,n===2||n===3){let e=this.el.content.firstChild;e.replaceWith(...e.childNodes)}for(;(i=E.nextNode())!==null&&c.length<s;){if(i.nodeType===1){if(i.hasAttributes())for(let e of i.getAttributeNames())if(e.endsWith(me)){let t=u[o++],n=i.getAttribute(e).split(y),r=/([.?@])?(.*)/.exec(t);c.push({type:1,index:a,name:r[2],strings:n,ctor:r[1]===`.`?Ne:r[1]===`?`?Pe:r[1]===`@`?Fe:O}),i.removeAttribute(e)}else e.startsWith(y)&&(c.push({type:6,index:a}),i.removeAttribute(e));if(Ee.test(i.tagName)){let e=i.textContent.split(y),t=e.length-1;if(t>0){i.textContent=fe?fe.emptyScript:``;for(let n=0;n<t;n++)i.append(e[n],_e()),E.nextNode(),c.push({type:2,index:++a});i.append(e[t],_e())}}}else if(i.nodeType===8){if(i.data===he)c.push({type:2,index:a});else{let e=-1;for(;(e=i.data.indexOf(y,e+1))!==-1;)c.push({type:7,index:a}),e+=y.length-1}}a++}}static createElement(e,t){let n=b.createElement(`template`);return n.innerHTML=e,n}};function D(e,t,n=e,r){if(t===w)return t;let i=r===void 0?n._$Cl:n._$Co?.[r],a=ve(t)?void 0:t._$litDirective$;return i?.constructor!==a&&(i?._$AO?.(!1),a===void 0?i=void 0:(i=new a(e),i._$AT(e,n,r)),r===void 0?n._$Cl=i:(n._$Co??=[])[r]=i),i!==void 0&&(t=D(e,i._$AS(e,t.values),i,r)),t}var je=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:n}=this._$AD,r=(e?.creationScope??b).importNode(t,!0);E.currentNode=r;let i=E.nextNode(),a=0,o=0,s=n[0];for(;s!==void 0;){if(a===s.index){let t;s.type===2?t=new Me(i,i.nextSibling,this,e):s.type===1?t=new s.ctor(i,s.name,s.strings,this,e):s.type===6&&(t=new Ie(i,this,e)),this._$AV.push(t),s=n[++o]}a!==s?.index&&(i=E.nextNode(),a++)}return E.currentNode=b,r}p(e){let t=0;for(let n of this._$AV)n!==void 0&&(n.strings===void 0?n._$AI(e[t]):(n._$AI(e,n,t),t+=n.strings.length-2)),t++}},Me=class e{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,n,r){this.type=2,this._$AH=T,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=n,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=D(this,e,t),ve(e)?e===T||e==null||e===``?(this._$AH!==T&&this._$AR(),this._$AH=T):e!==this._$AH&&e!==w&&this._(e):e._$litType$===void 0?e.nodeType===void 0?be(e)?this.k(e):this._(e):this.T(e):this.$(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==T&&ve(this._$AH)?this._$AA.nextSibling.data=e:this.T(b.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:n}=e,r=typeof n==`number`?this._$AC(e):(n.el===void 0&&(n.el=Ae.createElement(Oe(n.h,n.h[0]),this.options)),n);if(this._$AH?._$AD===r)this._$AH.p(t);else{let e=new je(r,this),n=e.u(this.options);e.p(t),this.T(n),this._$AH=e}}_$AC(e){let t=De.get(e.strings);return t===void 0&&De.set(e.strings,t=new Ae(e)),t}k(t){ye(this._$AH)||(this._$AH=[],this._$AR());let n=this._$AH,r,i=0;for(let a of t)i===n.length?n.push(r=new e(this.O(_e()),this.O(_e()),this,this.options)):r=n[i],r._$AI(a),i++;i<n.length&&(this._$AR(r&&r._$AB.nextSibling,i),n.length=i)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let t=de(e).nextSibling;de(e).remove(),e=t}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},O=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,n,r,i){this.type=1,this._$AH=T,this._$AN=void 0,this.element=e,this.name=t,this._$AM=r,this.options=i,n.length>2||n[0]!==``||n[1]!==``?(this._$AH=Array(n.length-1).fill(/* @__PURE__ */ new String),this.strings=n):this._$AH=T}_$AI(e,t=this,n,r){let i=this.strings,a=!1;if(i===void 0)e=D(this,e,t,0),a=!ve(e)||e!==this._$AH&&e!==w,a&&(this._$AH=e);else{let r=e,o,s;for(e=i[0],o=0;o<i.length-1;o++)s=D(this,r[n+o],t,o),s===w&&(s=this._$AH[o]),a||=!ve(s)||s!==this._$AH[o],s===T?e=T:e!==T&&(e+=(s??``)+i[o+1]),this._$AH[o]=s}a&&!r&&this.j(e)}j(e){e===T?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??``)}},Ne=class extends O{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===T?void 0:e}},Pe=class extends O{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==T)}},Fe=class extends O{constructor(e,t,n,r,i){super(e,t,n,r,i),this.type=5}_$AI(e,t=this){if((e=D(this,e,t,0)??T)===w)return;let n=this._$AH,r=e===T&&n!==T||e.capture!==n.capture||e.once!==n.once||e.passive!==n.passive,i=e!==T&&(n===T||r);r&&this.element.removeEventListener(this.name,this,n),i&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH==`function`?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},Ie=class{constructor(e,t,n){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=n}get _$AU(){return this._$AM._$AU}_$AI(e){D(this,e)}},Le={M:me,P:y,A:he,C:1,L:ke,R:je,D:be,V:D,I:Me,H:O,N:Pe,U:Fe,B:Ne,F:Ie};(0,ue.litHtmlPolyfillSupport)?.(Ae,Me),(ue.litHtmlVersions??=[]).push(`3.3.3`);var Re=(e,t,n)=>{let r=n?.renderBefore??t,i=r._$litPart$;if(i===void 0){let e=n?.renderBefore??null;r._$litPart$=i=new Me(t.insertBefore(_e(),e),e,void 0,n??{})}return i._$AI(e),i},ze=globalThis,k=class extends g{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=Re(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return w}};k._$litElement$=!0,k.finalized=!0,ze.litElementHydrateSupport?.({LitElement:k}),(0,ze.litElementPolyfillSupport)?.({LitElement:k}),(ze.litElementVersions??=[]).push(`4.2.2`);var Be=[`Mo`,`Di`,`Mi`,`Do`,`Fr`,`Sa`,`So`],Ve=[`Montag`,`Dienstag`,`Mittwoch`,`Donnerstag`,`Freitag`,`Samstag`,`Sonntag`],He=[`Januar`,`Februar`,`März`,`April`,`Mai`,`Juni`,`Juli`,`August`,`September`,`Oktober`,`November`,`Dezember`],Ue=e=>String(e).padStart(2,`0`);function We(e){return Math.round(e*60)}function A(e){let t=Math.abs(We(e)),n=`${Math.floor(t/60)}:${Ue(t%60)}`;return We(e)<0?`−${n}`:n}var j=e=>`${A(e)}\u00a0h`;function Ge(e){return Be[qe(e)]}function M(e,t){let[n,r,i]=e.split(`-`);return`${i}.${r}.${t===void 0||n===t.slice(0,4)?``:n}`}function Ke(e){let{worked_h:t,credit_h:n,estimated_h:r,target_h:i}=e;if(!n)return i?`von ${j(i)} Soll`:``;let a=t+n;return`Mit Einsatz ${i?`${A(a)} von ${j(i)}`:j(a)}${r?` · davon ${j(r)} geschätzt`:``}`}function qe(e){return(new Date(e).getUTCDay()+6)%7}function N(e){return Ve[qe(e)]}function Je(e,t,n){let[r,i]=[e,t].map(e=>e.split(`-`).map(Number)),a=e=>He[e[1]-1],o=r[1]===i[1]?`${r[2]}.`:`${r[2]}. ${a(r)}`,s=r[1]===i[1]?`–`:` – `,c=t.slice(0,4)===n.slice(0,4)?``:` ${i[0]}`;return`${o}${s}${i[2]}. ${a(i)}${c}`}var Ye=864e5;function P(e,t){return new Date(Date.parse(e)+t*Ye).toISOString().slice(0,10)}function F(e,t){return(Date.parse(t)-Date.parse(e))/Ye}function Xe(e,t){return P(e,7*t)}function I(e,t){return t>=e&&t<Xe(e,1)}var Ze=/^(\d{1,2})[:.]?(\d{2})$/,Qe=/^\d{1,2}$/;function L(e){let t=e.trim();if(Qe.test(t))return Number(t)>23?null:`${t.padStart(2,`0`)}:00`;let[,n,r]=Ze.exec(t)??[];return!r||Number(n)>23||Number(r)>59?null:`${n.padStart(2,`0`)}:${r}`}var $e=/^([+-])?(\d+):(\d{2})$/,et=/^([+-])?(?:(\d+)(?:[.,](\d+))?|[.,](\d+))$/;function R(e){let t=e.trim().replace(`−`,`-`),n=$e.exec(t);if(n){let e=n[1]===`-`?-1:1;return Number(n[3])>59?null:e*(Number(n[2])*60+Number(n[3]))}let r=et.exec(t);if(!r)return null;let[,i,a=`0`,o,s]=r,c=o??s??`0`,l=10n**BigInt(c.length),u=(BigInt(c)*120n+l)/(2n*l),d=Number(BigInt(a)*60n+u);return i===`-`?-d:d}function tt(e,t=1/0){let n=R(e);if(n===null||n<0||n>t*60)return null;let r=A(n/60);return r===e.trim()?null:r}function nt(e){return L(e)!==null}function rt(e,t,n){return n<t?P(e,1):e}var it=(e,t)=>e===void 0?t:L(e)??e;function z(e,t){let n=e.end_date===null?void 0:F(e.date,e.end_date),r=t.startDay??0,i=t.end!==void 0&&nt(t.end)&&it(t.end,``)<it(t.start,e.start_time),a=i&&(n===void 0||n===r),o=!i&&t.end!==void 0&&nt(t.end)&&n===r+1&&(e.end_time??``)<e.start_time?r:n??r;return{start:r,end:t.endDay??(a?r+1:o),stored:n??0,before:i}}function at(e,t){let n={},r=z(e,t),i=(t,n)=>`${P(e.date,t)} ${n}:00`;if(t.start!==void 0||t.startDay!==void 0){let a=i(r.start,it(t.start,e.start_time));a!==i(0,e.start_time)&&(n.start=a)}if(t.end!==void 0||t.endDay!==void 0){let a=it(t.end,e.end_time??``),o=i(r.end,a),s=e.end_time===null?``:i(r.stored,e.end_time);a!==``&&o!==s&&(n.end=o)}if(t.note!==void 0&&t.note!==e.note&&(n.note=t.note),e.kind!==`einsatz`)return n;t.credit===e.no_credit&&(n.no_credit=!t.credit);let a=t.hours?.trim();return a!==void 0&&a!==st(e.employer_minutes)&&(a===``?n.clear_employer_credit=!0:n.employer_credit_hours=a,a&&t.credit!==void 0&&(n.no_credit=!t.credit)),a&&t.credit===void 0&&e.no_credit&&(n.no_credit=!1),n}function ot(e,t){let n=at(e,t);return`start`in n||`end`in n}function B(e,t,n){let r=L(t),i=L(n);if(r===null||i===null)return null;let a=e=>Number(e.slice(0,2))*60+Number(e.slice(3)),o=e*1440+a(i)-a(r);return o>0?A(o/60):null}function st(e){return e===null?``:A(e/60)}var ct=`arbeitszeit`,lt=`Validation error: `;function ut(e,t){if(typeof e==`string`&&e)return e;if(e instanceof Error&&e.message)return e.message;if(typeof e==`object`&&e){let n=e;if(t&&n.translation_domain===ct&&typeof n.translation_key==`string`){let e=t(`component.${ct}.exceptions.${n.translation_key}.message`,n.translation_placeholders??{});if(e)return e}if(typeof n.message==`string`&&n.message)return n.message.startsWith(lt)?n.message.slice(18):n.message}return`Unbekannter Fehler`}var dt=(e,t)=>e===null||t===null?``:`${e} ${t}:00`,ft={start:{label:`Der Beginn wurde`,draft:[`start`,`startDay`],opened:e=>dt(e.date,e.start_time)},end:{label:`Das Ende wurde`,draft:[`end`,`endDay`],opened:e=>dt(e.end_date,e.end_time)},note:{label:`Die Notiz wurde`,draft:[`note`],opened:e=>e.note},no_credit:{label:`Die Anrechnung wurde`,draft:[`credit`],opened:e=>e.no_credit},employer_minutes:{label:`Die Stunden laut Arbeitgeber wurden`,draft:[`hours`],opened:e=>e.employer_minutes}},pt=e=>ft[e].draft,mt=e=>e in ft?e:`employer_minutes`,ht=(e,t,n)=>Object.fromEntries(Object.keys(t).map(mt).map(t=>[t,t in n?n[t]:ft[t].opened(e)]));function gt(e,t){return e===`employer_minutes`?t.clear_employer_credit?null:t.employer_credit_hours:t[e]}function _t(e,t,n){if(t===`start`||t===`end`){let t=String(n);if(t===``)return`leer`;let r=t.slice(0,10),i=t.slice(11,16);return r===e.date?i:`${N(r)} ${i}`}return t===`note`?`„${String(n)}“`:t===`no_credit`?n?`nicht anrechnen`:`anrechnen`:n===null||n===``?`leer`:typeof n==`number`?A(n/60):String(n)}var vt=(e,t)=>`${ft[t.field].label} inzwischen auf ${_t(e,t.field,t.stored)} geändert.`,yt={urlaub:`Urlaub`,krank:`Krank`,gleittag:`Gleittag`,buerotag:`Bürotag`,sonstiges:`Sonstiges`},bt={work:`Arbeit`,einsatz:`Einsatz`},xt=`Gelöscht`;function V(e,t,n,r){var i=arguments.length,a=i<3?t:r===null?r=Object.getOwnPropertyDescriptor(t,n):r,o;if(typeof Reflect==`object`&&typeof Reflect.decorate==`function`)a=Reflect.decorate(e,t,n,r);else for(var s=e.length-1;s>=0;s--)(o=e[s])&&(a=(i<3?o(a):i>3?o(t,n,a):o(t,n))||a);return i>3&&a&&Object.defineProperty(t,n,a),a}var H=(e,t,n,r=``,{aria:i,expanded:a,pressed:o}={})=>C`<button
    type="button"
    class=${r}
    data-action=${e}
    aria-label=${i??T}
    aria-expanded=${a??T}
    aria-pressed=${o??T}
    @click=${n}
  >
    ${t}
  </button>`;function U(e,t,n,r,{type:i=`text`,mode:a=`text`,placeholder:o=``,cls:s=``,aria:c=``}={}){return C`<label class="field ${s}"
    >${t}
    <input
      type=${i}
      inputmode=${a}
      placeholder=${o}
      autocomplete="off"
      aria-label=${c||T}
      data-field=${e}
      .value=${n}
      @input=${e=>r(e.target.value)}
  /></label>`}function St(e,t,n,r,{placeholder:i=``,cls:a=``,max:o=1/0,aria:s=``}={}){let c=tt(n,o);return C`<div class="hours ${a}">
    ${U(e,t,n,r,{placeholder:i,aria:s})}
    ${c===null?T:C`<span class="meta" data-preview>= ${c} h</span>`}
  </div>`}function Ct(e){let{value:t,selectionStart:n,selectionEnd:r}=e,i=t.replace(/[,.]/g,`:`);return i===t?t:(e.value=i,e.setSelectionRange(n,r),i)}var wt=(e,t,n,r)=>C`<label class="field time"
    >${t}
    <input
      type="text"
      inputmode="numeric"
      placeholder="HH:MM"
      autocomplete="off"
      data-field=${e}
      .value=${n}
      @input=${e=>r(Ct(e.target))}
      @blur=${e=>{let t=e.target,n=L(t.value);n!==null&&n!==t.value&&queueMicrotask(()=>{t.isConnected&&(t.value=n,r(n))})}}
  /></label>`,Tt=(e,t,n,r)=>C`<label class="check"
    ><input
      type="checkbox"
      data-field=${e}
      .checked=${n}
      @change=${e=>r(e.target.checked)}
    />
    ${t}</label
  >`,Et=(e,t,n,r,i)=>C`<label class="field"
    >${t}
    <select
      data-field=${e}
      @change=${e=>i(e.target.value)}
    >
      ${Object.entries(n).map(([e,t])=>C`<option value=${e} ?selected=${e===r}>
            ${t}
          </option>`)}
    </select></label
  >`,Dt=(e,t,n,r)=>C`${H(`confirm-${e}`,t,n,`danger`)}
  ${H(`cancel-${e}`,`Nein`,r)}`,Ot=(e,t,n,r,i)=>C`<div class="conflict" role="alert" tabindex="-1" data-conflict=${e}>
    <p>${t}</p>
    <div class="actions">
      ${H(`keep-mine`,`Meinen Wert speichern (${n})`,()=>i(!0),`primary`)}
      ${H(`take-stored`,`${r} übernehmen`,()=>i(!1))}
    </div>
  </div>`,kt=e=>e===null?T:C`<p class="meta" data-duration>Dauer ${e} h</p>`,W=e=>e?C`<div class="error" data-error role="alert">${e}</div>`:T,At=e=>e.length?C`<ul class="entries" data-entries>
        ${e.map(e=>C`<li>${e}</li>`)}
      </ul>`:T,jt=`Bitte die Uhrzeit als HH:MM eingeben.`,Mt=720,Nt=e=>e!==null&&R(e)>Mt?e:null,Pt=/* @__PURE__ */ new WeakMap,Ft=0;function It(e){let t=[...e.querySelectorAll(`.conflict`)];Ft++;for(let e of t)Pt.has(e)||Pt.set(e,Ft);let n=Math.max(...t.map(e=>Pt.get(e))),r=t.find(e=>Pt.get(e)===n);for(let e of t)e.toggleAttribute(`data-next`,e===r)}var Lt=e=>`${bt[e.kind]} ${e.start_time}–${e.end_time??`läuft`}`,G=class extends k{constructor(...e){super(...e),this.backTo=`[data-action=save]`,this._sending=!1,this._keep=!1,this._edited=()=>{this._error=void 0,this._question=void 0}}createRenderRoot(){return this.addEventListener(`input`,this._edited),this.addEventListener(`change`,this._edited),this}updated(){It(this.getRootNode())}refusal(e){return ut(e,(e,t)=>this.hass.localize(e,t))}async send(e){if(this._sending)return!1;this._sending=!0,this._error=this._errorKey=void 0;try{return await e(),!0}catch(e){return this._error=this.refusal(e),this._errorKey=e.translation_key,!1}finally{this._sending=!1}}service(e,t){return this.hass.callService(`arbeitszeit`,e,t,void 0,!1)}async _overlapping(e){try{return(await this.hass.callWS({type:`arbeitszeit/overlaps`,...e})).sessions??[]}catch(e){this._error=this.refusal(e)}}async guard(e,t,n){if(this._question=void 0,e)this._question={long:e,next:()=>this.guard(null,t,n)};else{let e=t?await this._overlapping(t):[];if(!e)return;if(!e.length)return void await n();this._question={sessions:e,next:n}}await this.focusOn(`.conflict button`)}renderQuestion(){let e=this._question;if(!e)return T;let t=()=>(this._question=void 0,e.next()),n=`long`in e,r=H(`keep-editing`,`Abbrechen`,()=>{this._edited(),this.focusOn(this.backTo)});return C`<div
      class="conflict"
      role="alert"
      data-long=${n||T}
      data-overlap=${!n||T}
    >
      <p>
        ${`long`in e?`Die Arbeit dauert ${e.long} h. So speichern?`:`Überschneidet sich mit ${e.sessions.map(Lt).join(`, `)}. Diese Zeit zählt doppelt. Trotzdem speichern?`}
      </p>
      <div class="actions">
        ${H(n?`save-long`:`save-anyway`,n?`So speichern`:`Trotzdem speichern`,t,`primary`)}
        ${r}
      </div>
    </div>`}renderForm(e,t,n,{label:r=``,clashes:i=T,end:a=T}={}){return C`<form
      class="editor"
      aria-label=${r||T}
      @submit=${t=>{t.preventDefault(),e()}}
    >
      ${n} ${W(this._error)} ${this.renderQuestion()} ${i}
      <div class="actions" ?hidden=${!!this._question}>
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${H(`cancel`,`Abbrechen`,t)} ${a}
      </div>
    </form>`}async settle(e,t,n){if(e||this.emit(`az-changed`),this._keep||=e,t)return this.focusOn(`[data-conflict="${t}"]`);if(!this._keep)return this.focusOn(`[data-action=save]`);this._keep=!1,await n()}get dirty(){return!1}async focusOn(e){await this.updateComplete,this.querySelector(e)?.focus()}emit(e,t=``){this.dispatchEvent(new CustomEvent(e,{detail:t}))}};V([_({attribute:!1})],G.prototype,`hass`,void 0),V([v()],G.prototype,`_error`,void 0),V([v()],G.prototype,`_question`,void 0);var Rt=class extends G{constructor(...e){super(...e),this.backTo=`[data-action=confirm-einsatz]`}_confirm(){let e={session_id:this.session,confirm:!0};return this.guard(null,e,async()=>{let e={type:`arbeitszeit/confirm_session`,session_id:this.session},t=await this.send(()=>this.hass.callWS(e));this.emit(`az-changed`,t?`Bestätigt`:``)})}render(){return C`${this._question?T:H(`confirm-einsatz`,this.label,()=>this._confirm(),this.cls)}
    ${W(this._error)} ${this.renderQuestion()}`}};V([_({attribute:!1})],Rt.prototype,`session`,void 0),V([_()],Rt.prototype,`label`,void 0),V([_()],Rt.prototype,`cls`,void 0),e(`arbeitszeit-confirm-call`,Rt);var zt=(e,t)=>!I(e.week_start,t)&&(e.open_h!==0||e.calls>0),Bt=({weeks:e,today:t})=>e.filter(e=>zt(e,t)).reverse();function Vt(e,t){let n=Bt(e).filter(e=>e.week_start!==t);return n.find(e=>e.week_start<t)??n[0]}function Ht(e,t){let n=!e.worked_h&&e.booked_h===null;if(I(e.week_start,t))return{word:`läuft`,spoken:`laufende Woche`,style:`now`};if(e.worked_h&&e.booked_h===null)return{word:`fehlt`,spoken:`fehlt`,style:`missing`};if(e.open_h){let t=`${e.open_h>0?``:`+`}${A(-e.open_h)}`;return{word:t,spoken:`${t} Stunden`,style:`open`}}if(e.calls)return{word:`Einsatz`,spoken:`Einsatz offen`,style:`open`};if(n&&e.off){let t=e.off===`frei`?`frei`:yt[e.off]??e.off;return{word:t,spoken:t,style:`off`}}return n?{word:`–`,spoken:`keine Arbeit`,style:`off`}:{word:`✓`,spoken:`eingetragen`,style:`done`}}var Ut=e=>P(e.week_start,4).slice(0,7),Wt={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},Gt=e=>(...t)=>({_$litDirective$:e,values:t}),Kt=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,n){this._$Ct=e,this._$AM=t,this._$Ci=n}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}},{I:qt}=Le,Jt=e=>e,Yt=()=>document.createComment(``),Xt=(e,t,n)=>{let r=e._$AA.parentNode,i=t===void 0?e._$AB:t._$AA;if(n===void 0)n=new qt(r.insertBefore(Yt(),i),r.insertBefore(Yt(),i),e,e.options);else{let t=n._$AB.nextSibling,a=n._$AM,o=a!==e;if(o){let t;n._$AQ?.(e),n._$AM=e,n._$AP!==void 0&&(t=e._$AU)!==a._$AU&&n._$AP(t)}if(t!==i||o){let e=n._$AA;for(;e!==t;){let t=Jt(e).nextSibling;Jt(r).insertBefore(e,i),e=t}}}return n},K=(e,t,n=e)=>(e._$AI(t,n),e),Zt={},Qt=(e,t=Zt)=>e._$AH=t,$t=e=>e._$AH,en=e=>{e._$AR(),e._$AA.remove()},tn=(e,t,n)=>{let r=/* @__PURE__ */ new Map;for(let i=t;i<=n;i++)r.set(e[i],i);return r},q=Gt(class extends Kt{constructor(e){if(super(e),e.type!==Wt.CHILD)throw Error(`repeat() can only be used in text expressions`)}dt(e,t,n){let r;n===void 0?n=t:t!==void 0&&(r=t);let i=[],a=[],o=0;for(let t of e)i[o]=r?r(t,o):o,a[o]=n(t,o),o++;return{values:a,keys:i}}render(e,t,n){return this.dt(e,t,n).values}update(e,[t,n,r]){let i=$t(e),{values:a,keys:o}=this.dt(t,n,r);if(!Array.isArray(i))return this.ut=o,a;let s=this.ut??=[],c=[],l,u,d=0,f=i.length-1,p=0,m=a.length-1;for(;d<=f&&p<=m;)if(i[d]===null)d++;else if(i[f]===null)f--;else if(s[d]===o[p])c[p]=K(i[d],a[p]),d++,p++;else if(s[f]===o[m])c[m]=K(i[f],a[m]),f--,m--;else if(s[d]===o[m])c[m]=K(i[d],a[m]),Xt(e,c[m+1],i[d]),d++,m--;else if(s[f]===o[p])c[p]=K(i[f],a[p]),Xt(e,i[d],i[f]),f--,p++;else if(l===void 0&&(l=tn(o,p,m),u=tn(s,d,f)),l.has(s[d])){if(l.has(s[f])){let t=u.get(o[p]),n=t===void 0?null:i[t];if(n===null){let t=Xt(e,i[d]);K(t,a[p]),c[p]=t}else c[p]=K(n,a[p]),Xt(e,i[d],n),i[t]=null;p++}else en(i[f]),f--}else en(i[d]),d++;for(;p<=m;){let t=Xt(e,c[m+1]);K(t,a[p]),c[p++]=t}for(;d<=f;){let e=i[d++];e!==null&&en(e)}return this.ut=o,Qt(e,c),w}}),nn=600,rn=e=>`${+!!e.form_handed_in} ${e.date} ${e.start_time}`,an=(e,t,n)=>e?[`${e} ${e===1?t:n}`]:[],J=class extends G{constructor(...e){super(...e),this._unfolded=!1,this._done={},this._hours={},this._order=[],this._answered=0}disconnectedCallback(){super.disconnectedCallback(),this._fold(!1)}_fold(e){this._unfolded=e,this._row=void 0,this._done={},this._order=[],this._error=void 0}_tap(e){Date.now()-this._answered>=nn&&e()}async _write(e,t,n){let r,i=await this.send(async()=>{r=await this.hass.callWS({type:`arbeitszeit/save_session`,session_id:e,...t,shown:n})});return await this.reload(),this._answered=Date.now(),i?!r?.conflicts?.length:void 0}async _change(e,t,n,r,i){let a=e.session_id,o=e.shown,s=await this._write(a,n,o);if(s===!1&&(this._error=`Inzwischen geändert, nicht gespeichert.`),!s)return;let c={...o,...i};this._done={...this._done,[a]:{call:e,words:t,back:r,shown:c}},this._row=void 0,delete this._hours[a],await this.focusOn(`[data-einsatz-question="${a}"] [data-action=undo]`)}async _undo(e){let{back:t,shown:n}=this._done[e],r=await this._write(e,t,n);if(r===void 0)return;r||(this._error=`Inzwischen geändert, nicht zurückgenommen.`);let i={...this._done};delete i[e],this._done=i,await this.focusOn(`[data-einsatz-question="${e}"] .head`)}_credit(e){let t=this._hours[e.session_id]?.trim();if(!t)return;let n=R(t);this._change(e,`${n===null?t:A(n/60)} h gespeichert`,{employer_credit_hours:t},{clear_employer_credit:!0,no_credit:!1},{employer_minutes:n})}_none(e){return this._change(e,`Nicht angerechnet`,{no_credit:!0},{no_credit:!1},{no_credit:!0})}_handIn(e,t){let n=e=>e?{form_handed_in:e}:{clear_form_handed_in:!0};return this._change(e,t?`Abgegeben`:`Formular wieder offen`,n(t),n(e.form_handed_in),{form_handed_in:t})}_status(e){return e.form_handed_in===null?`Formular offen`:`Gutschrift offen seit ${M(e.form_handed_in,this.today)}`}_span(e){return`${Ge(e.date)} ${M(e.date,this.today)} ${e.start_time}–${e.end_time}`}_renderForm(e){let t=e.session_id;return C`<form
      class="actions"
      @submit=${t=>{t.preventDefault(),this._tap(()=>this._credit(e))}}
    >
      ${St(`credit-${t}`,`Stunden laut Arbeitgeber`,this._hours[t]??``,e=>this._hours={...this._hours,[t]:e},{placeholder:`z. B. 1:30`,aria:`Gutschrift für ${this._span(e)}`})}
      <button
        type="submit"
        data-action="save-credit"
        ?disabled=${!this._hours[t]?.trim()}
      >
        Speichern
      </button>
      ${e.form_handed_in===null?H(`handed-in`,`Abgegeben`,()=>this._tap(()=>this._handIn(e,this.today))):H(`not-handed-in`,`Doch nicht abgegeben`,()=>this._tap(()=>this._handIn(e,null)))}
      ${H(`credit-none`,`Nicht angerechnet`,()=>this._tap(()=>this._none(e)))}
      <span class="meta">geschätzt ${j(e.estimate_h)}</span>
    </form>`}_renderCall(e){let t=this.calls.find(t=>t.session_id===e),n=this._done[e],r=t??n.call,i=this._row===e,a=()=>this._tap(()=>this._row=i?void 0:e),o=n?C`<span role="status">${n.words}</span>`:this._status(r),s=t?C`<button
          type="button"
          class="head"
          aria-expanded=${i}
          @click=${a}
        >
          <span>${this._span(r)} · ${o}</span>
        </button>`:C`<div class="head">
          <span>${this._span(r)} · ${o}</span>
        </div>`;return C`<div class="call" data-call=${e} data-einsatz-question=${e}>
      ${n?C`<div class="line done">
              ${s}
              ${H(`undo`,`Rückgängig`,()=>this._tap(()=>this._undo(e)))}
            </div>`:s}
      ${t&&i?this._renderForm(t):T}
    </div>`}render(){let e=Object.values(this._done);if(!this.calls.length&&!e.length)return T;let t=this.calls.filter(e=>e.form_handed_in===null).length,n=[...an(t,`Formular offen`,`Formulare offen`),...an(this.calls.length-t,`Gutschrift offen`,`Gutschriften offen`)],r=new Map([...this.calls,...e.map(e=>e.call)].map(e=>[e.session_id,e])),i=[...r.values()].sort((e,t)=>rn(e).localeCompare(rn(t))).map(e=>e.session_id),a=[...this._order,...i.filter(e=>!this._order.includes(e))];this._unfolded&&(this._order=a);let o=a.filter(e=>r.has(e));return C`<section class="box calls az">
      <button
        type="button"
        class="fold"
        data-action="calls"
        aria-expanded=${this._unfolded}
        @click=${()=>this._tap(()=>this._fold(!this._unfolded))}
      >
        <strong>${n.join(` · `)||`Nichts mehr offen`}</strong>
        <span aria-hidden="true">${this._unfolded?`▴`:`▾`}</span>
      </button>
      ${W(this._error)}
      ${this._unfolded?q(o,e=>e,e=>this._renderCall(e)):T}
    </section>`}};V([_({attribute:!1})],J.prototype,`calls`,void 0),V([_({attribute:!1})],J.prototype,`today`,void 0),V([_({attribute:!1})],J.prototype,`reload`,void 0),V([v()],J.prototype,`_unfolded`,void 0),V([v()],J.prototype,`_row`,void 0),V([v()],J.prototype,`_done`,void 0),V([v()],J.prototype,`_hours`,void 0),e(`arbeitszeit-open-calls`,J);var on=1e3,sn=1e4,cn=`startet erst wieder automatisch, wenn du den Schreibtisch kurz verlässt`,ln={inaktiv:`Inaktiv`,arbeitet:`Arbeitet`,weg:`Weg`,nachfrage:`Nachfrage`,einsatz:`Einsatz`},un=class extends G{willUpdate(e){if(!e.has(`current`))return;let t=e.get(`current`),n=this.current,r=t&&t.running?.id!==n.running?.id;this.lock.awaiting?(this.lock.awaiting=this.lock.running=!1,this.lock.until=performance.now()+on):(r&&(this.lock.until=Math.max(this.lock.until,performance.now()+on)),(r||t&&t.status!==n.status)&&(this._error=void 0))}_wait(e){Object.assign(this.lock,e,{until:performance.now()+sn}),setTimeout(()=>this.requestUpdate(),sn),this.requestUpdate()}async _tap(e){if(performance.now()<this.lock.until)return;let t=this.current.token,n={};this._wait({tap:n,running:!0,awaiting:!1}),this._error=void 0;let r;try{await this.hass.callWS({type:`arbeitszeit/start_stop`,action:e,shown:t})}catch(e){r=this.refusal(e)}this.lock.tap===n&&(this._error=r,this._wait({awaiting:!0}),this.reload())}_held(e){e.repeat&&(e.key===`Enter`||e.key===` `)&&e.preventDefault()}_since(e){return`seit ${e.started_today?``:`${N(e.date)}, `}${e.start_time} · ${A(e.worked_h)} h`}_button(e){let t=e?`stop`:`start`;return C`<button
      type="button"
      class=${e?``:`primary`}
      data-action=${t}
      aria-disabled=${!!this.lock.running&&performance.now()<this.lock.until}
      @click=${()=>this._tap(t)}
      @keydown=${this._held}
    >
      ${e?`Stoppen`:`Starten`}
    </button>`}_label(){let{status:e,running:t,away_since:n,paused:r}=this.current;return n&&(e===`weg`||e===`nachfrage`)?`Weg seit ${n}`:r&&e===`inaktiv`&&!t?`${ln.inaktiv} · ${cn}`:ln[e]}_today(){let{counted_h:e,target_h:t,counting:n}=this.current.today_figures;if(!e&&!t)return T;let r=Math.round((t-e)*60),i=n&&r>0?` · noch ${j(r/60)}`:``;return C`<span class="today" data-today
      >Heute ${j(e)}${i}</span
    >`}render(){let{status:e,running:t}=this.current;return C`<div class="status-bar">
      <span class="dot ${e}" aria-hidden="true"></span>
      <span class="what"
        ><strong role="status" data-status tabindex="-1"
          >${this._label()}</strong
        >
        ${t?C`<span class="meta">${this._since(t)}</span>`:T}</span
      >
      ${e===`einsatz`?T:this._button(t)} ${this._today()}
      ${W(this._error)}
    </div>`}};V([_({attribute:!1})],un.prototype,`current`,void 0),V([_({attribute:!1})],un.prototype,`reload`,void 0),V([_({attribute:!1})],un.prototype,`lock`,void 0);var dn=s`
  .status-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
  }
  .status-bar strong {
    font-weight: 500;
  }
  .status-bar button {
    margin-left: auto;
    min-width: 112px;
    min-height: 44px;
  }
  .status-bar button[aria-disabled="true"] {
    opacity: 0.5;
    cursor: default;
  }
  .status-bar .today {
    flex-basis: 100%;
  }
  .status-bar .error {
    flex-basis: 100%;
    margin: 0;
  }
  .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--divider-color);
  }
  .dot.arbeitet {
    background: var(--success-color, #43a047);
  }
  .dot.weg,
  .dot.nachfrage,
  .dot.einsatz {
    background: var(--warning-color, #ff9800);
  }
`;e(`arbeitszeit-status-bar`,un);var fn=6e4,pn=s`
  :host {
    display: block;
    container-type: inline-size;
    color: var(--primary-text-color);
  }
  :host([hidden]) {
    display: none;
  }
  .meta {
    color: var(--secondary-text-color);
    font-size: 13px;
  }
  .error {
    border-radius: 8px;
    padding: 8px 12px;
    margin: 8px 0;
    background: var(--error-color, #db4437);
    color: #fff;
  }
  button {
    font: inherit;
    min-height: 40px;
    padding: 0 14px;
    border-radius: 20px;
    border: 1px solid var(--divider-color);
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
    cursor: pointer;
  }
  button.primary {
    background: var(--primary-color);
    border-color: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  button.danger {
    background: var(--error-color, #db4437);
    border-color: var(--error-color, #db4437);
    color: #fff;
  }
`,Y=class extends k{constructor(...e){super(...e),this._subscribing=!1,this._started=!1,this._request=0,this._reload=()=>{this._load()}}accepts(e){return!0}failed(){}connectedCallback(){super.connectedCallback(),this._timer=setInterval(this._reload,fn),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),clearInterval(this._timer),this._unsubscribe?.(),this._unsubscribe=void 0}async _subscribe(){let e=this.hass;if(!(!e?.connection||this._unsubscribe||this._subscribing)){this._subscribing=!0;try{let t=await e.connection.subscribeMessage(this._reload,{type:`arbeitszeit/subscribe`});this.isConnected?this._unsubscribe=t:t()}catch{}finally{this._subscribing=!1}}}willUpdate(e){e.has(`hass`)&&this.hass&&(this._subscribe(),this._started||this._load())}async _load(){if(!this.hass)return;if(!this._started)try{await this.hass.loadBackendTranslation(`exceptions`,`arbeitszeit`)}catch{}this._started=!0;let e=++this._request;try{let t=await this.hass.callWS(this.message());if(e!==this._request||!this.accepts(t))return;this._data=t,this._error=void 0}catch(t){if(e!==this._request)return;this.failed(),this._error=ut(t)}}async _focus(...e){await this.updateComplete,e.map(e=>this.renderRoot.querySelector(e)).find(Boolean)?.focus()}async _act(e){this._actionError=void 0;try{await e()}catch(e){this._actionError=ut(e,(e,t)=>this.hass.localize(e,t));return}await this._load()}};V([_({attribute:!1})],Y.prototype,`hass`,void 0),V([v()],Y.prototype,`_data`,void 0),V([v()],Y.prototype,`_error`,void 0),V([v()],Y.prototype,`_actionError`,void 0);var mn=1440;function hn(e){return{from:Math.min(360,...e.map(e=>Math.floor(e.from/60)*60)),to:mn}}function gn(e,t){return(e-t.from)/(t.to-t.from)*100}function _n(e,t){let n=gn(e.from,t),r=Math.max(gn(e.to,t)-n,.8);return`left:${n.toFixed(2)}%;width:${r.toFixed(2)}%`}function vn(e){let t=e=>String(e).padStart(2,`0`);return`${t(Math.floor(e/60))}:${t(e%60)}`}var yn={work:`Arbeit`,einsatz:`Einsatz`,absence:`Abwesenheit oder Bürotag`},X=class extends G{constructor(...e){super(...e),this._open=!1,this._entry={},this._asking={},this._conflicted=!1}get dirty(){return Object.keys(this._entry).length>0}async _ask(e,t){this._asking={...this._asking,[e]:t},await this.focusOn(`[data-action=${t?`cancel-`:``}${e}]`)}_set(e){this._entry={...this._entry,...e}}_choose(e){this._kind=e,this._entry={},this._asking={},this._error=void 0,this._question=void 0,this._conflicted=!1}async _submit(e,t,n){await this.send(()=>this.service(e,t))?(this._open=!1,this._leave(),this.emit(`az-done`,n)):this._conflicted||=/^absence_(exists|session_conflict)$/.test(this._errorKey??``)}async _leave(){this._choose(),await this.focusOn(`[data-action=add]`)}_saveSession(e){let t=L(this._entry.start??``),n=L(this._entry.end??``);if(!t||!n)return this._error=jt;let r=this.day.date,i=rt(r,t,n),a=this._entry.note,o={date:r,start:t,end:n,kind:e,...i!==r&&{end_date:i},...a&&{note:a}},s=e===`work`?Nt(B(i===r?0:1,t,n)):null,c={kind:e,start:`${r} ${t}:00`,end:`${i} ${n}:00`};return this.guard(s,c,()=>this._submit(`add_session`,o,`Gespeichert`))}_saveAbsence(){let{kind:e=`urlaub`,until:t,note:n,force:r}=this._entry;return this._submit(`add_absence`,{start_date:this.day.date,end_date:t||this.day.date,kind:e,...n&&{note:n},...r&&{force:r}},`Gespeichert`)}_renderSessionFields(){let e=L(this._entry.start??``),t=L(this._entry.end??``),n=B(e&&t&&t<e?1:0,e??``,t??``);return C`<div class="fields">
        ${wt(`start`,`Beginn`,this._entry.start??``,e=>this._set({start:e}))}
        ${wt(`end`,`Ende`,this._entry.end??``,e=>this._set({end:e}))}
        ${U(`note`,`Notiz`,this._entry.note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${e&&t&&t<e?C`<p class="meta">Ende am Folgetag</p>`:T}
      ${kt(n)}`}_renderRemove(e,t){let n={date:this.day.date},r=(e,t)=>H(e,t,()=>this._ask(e,!0),`danger-text`),i=(e,t={})=>Dt(e,`Wirklich entfernen`,()=>this._submit(`delete_absence`,{...n,...t},`Entfernt`),()=>this._ask(e,!1)),{remove:a,"remove-range":o}=this._asking;return C`<div class="line">
        <span>${`Eingetragen: ${yt[e]??e}`}</span>
        <span class="end">
          ${a?i(`remove`):r(`remove`,`Entfernen`)}
          ${t&&!a&&!o?r(`remove-range`,`Ganzen Zeitraum entfernen`):T}
        </span>
      </div>
      ${t&&o?C`<div class="line" data-remove-range>
              <span
                >${t.days} Tage vom ${M(t.first)} bis
                ${M(t.last)} entfernen?</span
              >
              <span class="end">
                ${i(`remove-range`,{whole_range:!0})}
              </span>
            </div>`:T}`}_renderAbsenceFields(){let{absence:e,absence_range:t}=this.day,n=this._entry.kind??`urlaub`;return C`${e?this._renderRemove(e,t):T}
      <div class="fields">
        ${Et(`kind`,`Art`,yt,n,e=>this._set({kind:e}))}
        ${U(`until`,`Bis`,this._entry.until??this.day.date,e=>this._set({until:e}),{type:`date`})}
        ${U(`note`,`Notiz`,this._entry.note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${this._conflicted?Tt(`force`,`Trotzdem eintragen`,this._entry.force??!1,e=>this._set({force:e})):T}`}_renderForm(e){return this.renderForm(()=>e===`absence`?this._saveAbsence():this._saveSession(e),()=>this._leave(),e===`absence`?this._renderAbsenceFields():this._renderSessionFields(),{label:`${yn[e]} für ${N(this.day.date)}`})}render(){return C`<button
        type="button"
        class="add"
        data-action="add"
        aria-expanded=${this._open}
        @click=${()=>{this._open=!this._open,this._choose()}}
      >
        <span aria-hidden="true">+</span> Für ${N(this.day.date)}
        eintragen
      </button>
      ${this._open?C`<div class="actions">
              ${Object.entries(yn).map(([e,t])=>H(`add-${e}`,t,()=>this._choose(e),``,{pressed:this._kind===e}))}
            </div>`:T}
      ${this._kind?this._renderForm(this._kind):T}`}};V([_({attribute:!1})],X.prototype,`day`,void 0),V([_({attribute:!1})],X.prototype,`today`,void 0),V([v()],X.prototype,`_open`,void 0),V([v()],X.prototype,`_kind`,void 0),V([v()],X.prototype,`_entry`,void 0),V([v()],X.prototype,`_asking`,void 0),V([v()],X.prototype,`_conflicted`,void 0),e(`arbeitszeit-day-entry`,X);var bn=e=>e.breaks.some(e=>e.status===`pending`);function xn(e,t){let n=!(e.worked_h+e.einsatz_credit_h)&&(e.date>t||!e.target_h);return e.date!==t&&n?`–`:A(e.worked_h)}function Sn(e){let t=[];e.absence&&t.push(yt[e.absence]??e.absence),e.holiday&&t.push(e.holiday);for(let n of e.blocks.filter(t=>t.date!==e.date))t.push(`${bt[n.kind]} von ${N(n.date)}, ${n.start_time} Uhr`);return e.sessions.some(e=>!e.confirmed)&&t.push(`Einsatz unbestätigt`),e.sessions.some(bn)&&t.push(`Pause offen`),t}function Cn(e,t){return C`<span class="track" aria-hidden="true">
    ${[...e.blocks].sort((e,t)=>e.kind===t.kind?0:e.kind===`work`?-1:1).map(e=>C`<span
            class="block ${e.kind} ${e.confirmed?``:`unconfirmed`}"
            data-block=${e.session_id}
            style=${_n(e,t)}
          ></span
          >${e.gaps.map(e=>C`<span
                class="gap"
                data-gap=${e.break_id}
                style=${_n(e,t)}
              ></span>`)}`)}
  </span>`}function wn(e,t,n,r,i){let a=xn(e,t.today),o=Sn(e),s=qe(e.date)>=5&&!e.blocks.length&&!o.length&&a===`–`;return C`<button
    type="button"
    class="day ${r?`open`:``} ${e.date===t.today?`today`:``} ${s?`compact`:``}"
    data-day=${e.date}
    aria-expanded=${r}
    aria-current=${e.date===t.today?`date`:T}
    @click=${i}
  >
    <span class="name"
      >${Ge(e.date)} ${Number(e.date.slice(8))}.</span
    >
    ${s?C`<span></span>`:Cn(e,n)}
    <span class="sr">
      ${e.blocks.map(e=>`${bt[e.kind]} ${vn(e.from)} bis ${vn(e.to)}, `)}
    </span>
    <span class="figures"
      ><strong>${a}</strong>
      ${e.date===t.today?C`<span class="meta">heute</span>`:T}
      ${e.einsatz_credit_h?C`<span class="meta extra"
              >+ ${j(e.einsatz_credit_h)}
              Einsatz${e.einsatz_estimated_h?` geschätzt`:``}</span
            >`:T}</span
    >
    ${o.length?C`<span class="notes">${o.join(` · `)}</span>`:T}
  </button>`}var Tn=e=>e.ends_with_alarm&&!e.alarm_unanswered,Z=class extends G{constructor(...e){super(...e),this._draft={},this._confirming=!1,this._clashes=[],this._rebased={}}willUpdate(){this.dirty||this._clashes.length||(this._opened=this.session,this._rebased={})}get dirty(){return Object.keys(this._draft).length>0}_set(e){this._draft={...this._draft,...e}}async _save(){let e=this.session,t=Tn(e)?{...this._draft,end:void 0,endDay:void 0}:this._draft,n=t.start??e.start_time,r=t.end??e.end_time??``;if(!nt(n)||r!==``&&!nt(r))return this._error=jt;if(r===``&&!e.running)return this._error=`Bitte ein Ende eingeben.`;let i=at(e,t);if(!Object.keys(i).length)return this._error=`Nichts geändert.`;let a=`start`in i||`end`in i,o=z(e,t),s=(/* @__PURE__ */ new Date()).toTimeString().slice(0,5),c=a&&e.kind===`work`?Nt(r===``?B(F(e.date,this.today)-o.start,n,s):B(o.end-o.start,n,r)):null,l=!e.confirmed&&`employer_credit_hours`in i,u=a||l?{session_id:e.id,start:i.start,end:i.end,...l&&{confirm:!0}}:null;return this.guard(c,u,()=>this._store(i))}async _store(e){let t=ht(this._opened??this.session,e,this._rebased),n={type:`arbeitszeit/save_session`,session_id:this.session.id,...e,shown:t},r;if(!await this.send(async()=>{r=await this.hass.callWS(n)}))return this.emit(`az-changed`);r?.conflicts?.length?this._clashes=r.conflicts.map(t=>({...t,mine:gt(t.field,e)})):this.emit(`az-done`,`Gespeichert`)}async _resolve(e,t){if(this._rebased[e.field]=e.stored,this._clashes=this._clashes.filter(t=>t!==e),!t){let t={...this._draft};for(let n of pt(e.field))delete t[n];this._draft=t}await this.settle(t,this._clashes[0]?.field,()=>this._save())}_renderClashes(){let e=this._opened??this.session,t=at(this.session,this._draft);return this._clashes.map(n=>{let r=gt(n.field,t);return Ot(n.field,vt(e,n),_t(e,n.field,r===void 0?n.mine:r),_t(e,n.field,n.stored),e=>this._resolve(n,e))})}async _ask(e){this._confirming=e,await this.focusOn(`[data-action=${e?`cancel-delete`:`delete`}]`)}async _delete(){this._confirming=!1;let e={session_id:this.session.id};await this.send(()=>this.service(`delete_session`,e))?this.emit(`az-done`,xt):await this.focusOn(`[data-action=delete]`)}async _setBreak(e,t){let n={type:`arbeitszeit/set_break`,break_id:e.id,deduct:t,shown:e.status};if(!await this.send(()=>this.hass.callWS(n)))return this.emit(`az-changed`);this.emit(`az-changed`,`Gespeichert`),await this.focusOn(`[data-pause="${e.id}"] button`)}_renderDay(e){let t=z(this.session,this._draft)[e],n=e===`end`&&this.session.running?Array.from({length:F(this.session.date,this.today)+1},(e,t)=>t):[],r=[.../* @__PURE__ */ new Set([0,1,t,...n])].sort((e,t)=>e-t),i=t=>this._set(e===`start`?{startDay:t}:{endDay:t});return C`<label class="field"
      >${e===`start`?`Tag des Beginns`:`Tag des Endes`}
      <select
        data-field="${e}-day"
        @change=${e=>i(Number(e.target.value))}
      >
        ${r.map(e=>C`<option value=${e} .selected=${e===t}>
              ${N(P(this.session.date,e))}
            </option>`)}
      </select></label
    >`}_renderTimes(){let e=this.session,t=this._draft,n=z(e,t),r=n.stored>0||n.before||t.startDay!==void 0||t.endDay!==void 0||e.running&&this.today>e.date;return C`<div class="fields">
        ${wt(`start`,`Beginn`,t.start??e.start_time,e=>this._set({start:e}))}
        ${r?this._renderDay(`start`):T}
      </div>
      <div class="fields">
        ${Tn(e)?C`<p class="meta">Endet mit dem Alarm</p>`:C`${wt(`end`,`Ende`,t.end??e.end_time??``,e=>this._set({end:e}))}
              ${r?this._renderDay(`end`):T}`}
      </div>`}_renderDuration(){let e=this.session,t=this._draft,n=z(e,t),r=t.end??e.end_time;return Tn(e)||r===null||!ot(e,t)&&n.end<=n.start?T:kt(B(n.end-n.start,t.start??e.start_time,r))}_renderCredit(){let{confirmed:e,credit_date:t}=this.session;return this.crediting&&e&&t&&!ot(this.session,this._draft)?C`<p class="meta">Zählt für ${N(t)}.</p>`:T}_renderEinsatz(){let e=this.session,t=this._draft.credit??(!e.no_credit||!!this._draft.hours?.trim());return C`${e.confirmed?T:C`<div class="line">
              <span class="warn">Unbestätigt: zählt noch nicht.</span>
              <arbeitszeit-confirm-call
                .hass=${this.hass}
                .session=${e.id}
                label="Einsatz bestätigen"
                @az-changed=${async e=>{this.emit(`az-changed`,e.detail),await this.focusOn(`[data-action=save]`)}}
              ></arbeitszeit-confirm-call>
            </div>`}
      ${Tt(`credit`,`Als Arbeitszeit anrechnen`,t,e=>this._set({credit:e}))}
      <div class="fields">
        ${St(`hours`,`Stunden laut Arbeitgeber`,this._draft.hours??st(e.employer_minutes),e=>this._set({hours:e}),{placeholder:`z. B. 1:30`})}
      </div>
      ${t?this._renderCredit():T}`}_renderBreak(e){let t=`Pause ${e.start_time}–${e.end_time}`,n=(n,r,i,a)=>H(n,r,()=>this._setBreak(e,i),``,{aria:`${t}: ${a}`}),r=e.status===`deducted`?`Abgezogen`:`Zählt als Arbeit`;return C`<div class="line" data-pause=${e.id}>
      ${e.status===`pending`?C`<span>${t} · offen</span>
              ${n(`deduct-break`,`Abziehen`,!0,`abziehen`)}
              ${n(`keep-break`,`War Arbeit`,!1,`war Arbeit`)}`:C`<span>${t}</span>
              ${n(`toggle-break`,`${r} ⇄`,e.status!==`deducted`,`${r}, umschalten`)}`}
    </div>`}render(){let e=this.session,t=this._draft.note??e.note;return this.renderForm(()=>this._save(),()=>this.emit(`az-done`),C`${this._renderTimes()} ${this._renderDuration()}
        <div class="fields">
          ${U(`note`,`Notiz`,t,e=>this._set({note:e}),{cls:`grow`})}
        </div>
        ${e.kind===`einsatz`?this._renderEinsatz():T}
        ${e.breaks.map(e=>this._renderBreak(e))}`,{clashes:this._renderClashes(),end:C`<span class="end">
          ${this._confirming?Dt(`delete`,`Wirklich löschen`,()=>this._delete(),()=>this._ask(!1)):H(`delete`,`Löschen`,()=>this._ask(!0),`danger-text`)}
        </span>`})}};V([_({attribute:!1})],Z.prototype,`session`,void 0),V([_({attribute:!1})],Z.prototype,`crediting`,void 0),V([_({attribute:!1})],Z.prototype,`today`,void 0),V([v()],Z.prototype,`_draft`,void 0),V([v()],Z.prototype,`_confirming`,void 0),V([v()],Z.prototype,`_clashes`,void 0),e(`arbeitszeit-session-editor`,Z);var En=s`
  .az {
    font-size: 14px;
    --az-surface: var(--card-background-color, #fff);
    --az-neutral: var(--secondary-background-color, #f0f1f3);
    --az-work: var(--primary-color, #03a9f4);
    --az-einsatz: var(--warning-color, #ffa600);
  }
  .az button,
  .az input,
  .az select {
    font: inherit;
    min-height: 44px;
    min-width: 44px;
    border-radius: 8px;
    box-sizing: border-box;
  }
  .az input,
  .az select {
    font-size: 16px;
    max-width: 100%;
    padding: 4px 8px;
    border: 1px solid var(--divider-color);
    background: var(--az-surface);
    color: var(--primary-text-color);
  }
  .az button:focus-visible,
  .az input:focus-visible,
  .az select:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: -2px;
  }
  .az input[type="checkbox"] {
    min-height: 0;
    min-width: 0;
    width: 20px;
    height: 20px;
    margin: 0;
  }
  .weeknav,
  .legend,
  .line,
  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .editor:has(arbeitszeit-confirm-call .conflict) > .actions {
    display: none;
  }
  main:has(.conflict) button.primary:not(.conflict[data-next] button) {
    background: var(--card-background-color, #fff);
    border-color: var(--divider-color);
    color: var(--primary-text-color);
  }
  .whole {
    white-space: nowrap;
  }
  .az .actions[hidden] {
    display: none;
  }
  .weeknav {
    padding: 4px 12px 12px;
  }
  .weeknav .label {
    font-weight: 500;
  }
  .end {
    margin-left: auto;
  }
  .tools {
    display: flex;
    gap: 8px;
    flex-wrap: nowrap;
  }
  .totals {
    padding: 0 12px 12px;
  }
  .totals strong {
    font-size: 22px;
    font-weight: 500;
  }
  .axis,
  .az .day {
    display: grid;
    grid-template-columns: 64px minmax(0, 1fr) 100px;
    column-gap: 12px;
    align-items: center;
    padding-left: 12px;
    padding-right: 12px;
  }
  .axis .scale {
    grid-column: 2;
    position: relative;
    height: 18px;
    font-size: 11px;
    color: var(--secondary-text-color);
  }
  .scale span {
    position: absolute;
  }
  .az .day {
    width: 100%;
    padding-top: 10px;
    padding-bottom: 10px;
    border: 0;
    border-top: 1px solid var(--divider-color);
    border-radius: 0;
    background: transparent;
    text-align: left;
  }
  .az .day.compact {
    padding-top: 0;
    padding-bottom: 0;
  }
  .az .day.open,
  .detail {
    background: var(--az-neutral);
  }
  .az .day.today .name {
    color: var(--primary-color);
  }
  .name {
    font-weight: 500;
  }
  .track {
    position: relative;
    display: block;
    height: 22px;
    overflow: hidden;
    border-radius: 4px;
    background: var(--az-neutral);
  }
  .day.open .track {
    background: var(--az-surface);
  }
  .block,
  .gap {
    position: absolute;
    top: 0;
    bottom: 0;
  }
  .block {
    border-radius: 3px;
    background: var(--az-work);
  }
  .block.einsatz,
  .key.einsatz {
    background: var(--az-einsatz);
  }
  .block.unconfirmed {
    opacity: 0.5;
  }
  .gap {
    top: 5px;
    bottom: 5px;
    background: var(--az-surface);
  }
  .figures {
    grid-column: 3;
    text-align: right;
  }
  .figures strong {
    font-weight: 500;
  }
  .figures .extra {
    display: block;
    font-size: 12px;
    line-height: 1.3;
  }
  .notes {
    grid-column: 2 / -1;
    font-size: 12px;
    color: var(--secondary-text-color);
  }
  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .detail {
    padding: 4px 12px 14px;
  }
  .detail p {
    margin: 6px 0;
  }
  .az .row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    width: 100%;
    margin-top: 6px;
    padding: 10px 12px;
    text-align: left;
    background: var(--az-surface);
    border: 1px solid var(--divider-color);
  }
  .az .row[aria-expanded="true"] {
    border-color: var(--primary-color);
  }
  arbeitszeit-session-editor,
  arbeitszeit-day-entry,
  arbeitszeit-week-menu {
    display: block;
  }
  .editor,
  .menu {
    background: var(--az-surface);
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    padding: 12px;
    margin-top: 6px;
  }
  .menu {
    margin: 0 12px 12px;
  }
  .menu h3 {
    font-size: 15px;
    margin: 0 0 8px;
  }
  .fields {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 12px;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-width: 100%;
    font-size: 12px;
    color: var(--secondary-text-color);
  }
  .booking .name {
    min-width: 130px;
  }
  .booking .meta {
    min-width: 180px;
  }
  .entries {
    flex-basis: 100%;
    margin: 4px 0;
    padding-left: 18px;
  }
  .az button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .hours {
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-width: 100%;
  }
  .field.time input {
    width: 9ch;
  }
  .field.grow {
    flex: 1;
    min-width: 140px;
  }
  .check {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    margin-right: 16px;
  }
  .line {
    margin-bottom: 12px;
  }
  .warn {
    color: var(--error-color, #db4437);
  }
  .actions .end {
    display: flex;
    gap: 8px;
  }
  .az .add {
    margin-top: 10px;
    margin-bottom: 8px;
  }
  .az button[aria-pressed="true"] {
    border-color: var(--primary-color);
  }
  .az button.danger-text {
    color: var(--error-color, #db4437);
  }
  .legend {
    gap: 16px;
    padding: 10px 12px;
    border-top: 1px solid var(--divider-color);
    font-size: 13px;
    color: var(--secondary-text-color);
  }
  .key {
    display: inline-block;
    width: 10px;
    height: 10px;
    background: var(--az-work);
  }
  .status {
    color: var(--success-color, #43a047);
    padding: 0 12px;
  }
  .status:empty {
    display: none;
  }
  .detail .status {
    padding: 6px 0 0;
  }

  @container (max-width: 420px) {
    .axis,
    .az .day {
      grid-template-columns: 48px minmax(0, 1fr) 60px;
      column-gap: 8px;
      padding-left: 8px;
      padding-right: 8px;
    }
    .detail {
      padding-left: 8px;
      padding-right: 8px;
    }
    .editor {
      padding: 8px;
    }
  }
`,Dn=e=>e===null?null:Math.round(e*60),On=e=>e===null?``:A(e),kn=e=>e===null?`keine Buchung`:A(e/60),An=(e,t)=>({week:t.week_start,name:e,recorded:t.recorded_h,booked:t.booked_h,value:On(t.booked_h),entries:t.entries}),jn=class extends G{constructor(...e){super(...e),this._fields=[],this._clashes=[],this._typed=!1}get dirty(){return this._typed}willUpdate(e){let t=this._fields[0]?.week,n=t&&t!==this.booking.week_start;if(!e.has(`booking`)||n&&this._typed)return;let{before:r}=this.booking,i=[An(`Woche`,this.booking),...r?[An(`Vorwoche`,r)]:[]].map(e=>{let t=this._fields.find(t=>t.week===e.week),{recorded:n,entries:r}=e;return t?.typed?{...t,recorded:n,entries:r}:e}),a=this._fields.filter(e=>e.typed&&!i.some(t=>t.week===e.week)).map(e=>({...e,recorded:null,entries:[]}));this._fields=[...i,...a]}_update(e,t){this._fields=this._fields.map(n=>n.week===e?{...n,...t}:n)}async _save(){let e=[];for(let t of this._fields){let n=t.value.trim();if(n===On(t.booked))continue;let r=n===``?0:R(n);if(r===null||r<0||r>10080)return this._error=`${t.name}: „${n}“ ist keine gültige Stundenangabe (z. B. 28:15 oder 28,25, höchstens 168:00).`;e.push({date:t.week,hours:n,shown:Dn(t.booked)})}if(!e.length)return this.emit(`az-done`,``);let t={},n=await this.send(async()=>{t=await this.hass.callWS({type:`arbeitszeit/save_weeks`,weeks:e})});if(this._keep=!1,!n)return this.emit(`az-changed`);t.conflicts?.length?this._clashes=t.conflicts:this.emit(`az-done`,`Gespeichert`)}async _resolve(e,t){let n=e.stored===null?null:e.stored/60;this._update(e.date,t?{booked:n}:{booked:n,value:On(n)}),this._clashes=this._clashes.filter(t=>t!==e),await this.settle(t,this._clashes[0]?.date,()=>this._save())}_renderClash(e){let t=this._fields.find(t=>t.week===e.date).value.trim(),n=t===``?null:R(t),r=kn(e.stored);return Ot(e.date,C`Die Buchung der Woche ab ${M(e.date)} wurde inzwischen
      auf ${r} geändert.`,kn(n),r,t=>this._resolve(e,t))}_fill(e){this._typed=!0,this.dispatchEvent(new Event(`input`)),this._update(e.week,{value:A(e.recorded),typed:!0})}_renderField(e){let t=Dn(e.recorded);return C`<div class="line booking" data-booking=${e.week}>
      <span class="name">${e.name} ab ${M(e.week)}</span>
      <span class="meta"
        >${e.recorded===null?T:`erfasst ${A(e.recorded)}\u00a0h`}${e.booked===null?T:` · gebucht ${A(e.booked)}\u00a0h (leer = entfernen)`}</span
      >
      ${t&&t!==Dn(e.booked)?H(`take-recorded`,`${A(e.recorded)} übernehmen`,()=>this._fill(e)):T}
      ${St(`hours-${e.week}`,`Gebucht`,e.value,t=>{this._typed=!0,this._update(e.week,{value:t,typed:!0})},{aria:`Gebucht in der Woche ab ${M(e.week)}`,placeholder:`z. B. 28:15`})}
      ${At(e.entries)}
    </div>`}render(){return this.renderForm(()=>this._save(),()=>this.emit(`az-done`),this._fields.map(e=>this._renderField(e)),{label:`Woche buchen`,clashes:this._clashes.map(e=>this._renderClash(e))})}};V([_({attribute:!1})],jn.prototype,`booking`,void 0),V([v()],jn.prototype,`_fields`,void 0),V([v()],jn.prototype,`_clashes`,void 0),e(`arbeitszeit-week-booking`,jn);var Mn={this_week:`Diese Woche`,last_week:`Letzte Woche`,this_month:`Dieser Monat`,last_month:`Letzter Monat`,this_year:`Dieses Jahr`,last_year:`Letztes Jahr`,custom:`Eigener Zeitraum`},Nn=class extends G{constructor(...e){super(...e),this._fields={}}_set(e){this._fields={...this._fields,...e}}_export(){let{period:e=`this_month`,from:t,to:n}=this._fields,r=e===`custom`;return this.send(async()=>{let i=await this.hass.callWS({type:`arbeitszeit/export`,period:e,...r&&t&&{from:t},...r&&n&&{to:n}}),a=document.createElement(`a`);a.href=i.url,a.download=i.name,a.click()})}render(){let{period:e=`this_month`}=this._fields;return C`<div class="menu">
      ${W(this._error)}
      <section>
        <h3>CSV herunterladen</h3>
        <div class="fields">
          ${Et(`export-period`,`Zeitraum`,Mn,e,e=>this._set({period:e}))}
          ${e===`custom`?C`${U(`export-from`,`Von`,this._fields.from??``,e=>this._set({from:e}),{type:`date`})}
                ${U(`export-to`,`Bis`,this._fields.to??``,e=>this._set({to:e}),{type:`date`})}`:T}
        </div>
        <div class="actions">
          ${H(`export`,`Herunterladen`,()=>this._export())}
        </div>
      </section>
    </div>`}};V([v()],Nn.prototype,`_fields`,void 0),e(`arbeitszeit-week-menu`,Nn);var Q=class extends Y{constructor(){super(),this._menu=!1,this._message=``,this._where=`day`,this._gone=!1,this._booking=!1,this._wantsBooking=!1,this._reveal=!1,this._readLinks=()=>{let e=new URLSearchParams(location.search);if(e.get(`book`)!==`1`)return;this._openBooking(),e.delete(`book`);let t=e.toString();history.replaceState(history.state,``,`${location.pathname}${t?`?${t}`:``}${location.hash}`)},this._typed=()=>{this._message=``,this._target&&(this._target=void 0,this._load())},this._changed=(e,t=`day`)=>{this._message=e.detail,this._where=t,this._load()},this._readLinks()}connectedCallback(){super.connectedCallback(),window.addEventListener(`location-changed`,this._readLinks)}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener(`location-changed`,this._readLinks)}_openBooking(){let e=this._data,t=e&&!I(e.week_start,e.today);t&&this._typing()||(this._booking=!t,this._wantsBooking=this._reveal=!0,(t||this._target)&&this._go(`today`))}_form(e){return this.renderRoot?.querySelector(e)}_typing(){return[...this.renderRoot?.querySelectorAll(`arbeitszeit-session-editor, arbeitszeit-day-entry, arbeitszeit-week-booking`)??[]].some(e=>e.dirty)}message(){let e=`arbeitszeit/week`,t=this._target;if(!t&&this._typing())return{type:e,week_start:this._data.week_start};if(t&&`offset`in t)return{type:e,...t.offset&&{week_offset:t.offset}};let n=t?t.start:this._weekStart;return{type:e,...n&&{week_start:n}}}accepts(e){let t=this._target;return!t&&this._typing()&&e.week_start!==this._data.week_start?(this._load(),!1):(t&&(this._weekStart=`offset`in t&&!t.offset?void 0:e.week_start),t&&`start`in t&&(this._wanted=t.day),this._target=void 0,!0)}failed(){this._target=void 0}willUpdate(e){super.willUpdate(e);let t=this._data,n=e.get(`_data`);if(n&&t&&n.week_start!==t.week_start&&(this._openDay=void 0,this._form(`arbeitszeit-week-booking`)?.dirty||(this._booking=this._wantsBooking&&I(t.week_start,t.today)),this._wantsBooking=!1,this._show()),e.has(`_data`)&&t&&this._openDay===void 0){let e=e=>t.days.some(t=>t.date===e),n=e(this._wanted)?this._wanted:void 0;this._wanted=void 0,this._openDay=n??(e(t.today)?t.today:null),n&&this._focus(`[data-day="${n}"]`)}if(e.has(`_data`)&&t&&this._openSession&&!t.days.find(e=>e.date===this._openDay)?.sessions.some(e=>e.id===this._openSession)){let e=this.renderRoot.querySelector(`arbeitszeit-session-editor`)?.contains(this.renderRoot.activeElement);this._openSession=void 0,this._gone=!0,e&&this._focus(`[data-day="${this._openDay}"]`)}}updated(){if(It(this.renderRoot),!this._reveal)return;let e=this._form(`arbeitszeit-week-booking`);e&&(this._reveal=!1,e.updateComplete.then(()=>{let t=e.querySelector(`input`);t?.scrollIntoView?.({block:`center`}),t?.focus()}))}_next(e){if(e===`today`)return{offset:0};let t=this._target;return t&&`offset`in t?{offset:t.offset+e}:{start:Xe(t?.start??this._data.week_start,e)}}_show(e){this._openSession=e,this._message=``,this._gone=!1}_open(e){return this._target=e,this._openDay=void 0,this._show(),this._load()}_go(e){return this._open(this._next(e))}_atWeek(e){let t=this._data;return!this._target&&(e?t.week_start===e:I(t.week_start,t.today))}async _openWeek(e,t){e!==this._data?.week_start&&(await this._open({start:e}),await this.updateComplete),t&&this._data?.week_start===e&&await this._toggleBooking(!0)}_notice(e){this._message=e,this._where=`top`}_navExtra(){return T}_toggleDay(e){this._openDay=this._openDay===e?null:e,this._show()}_toggleSession(e){this._show(this._openSession===e?void 0:e)}async _closeSession(e,t){let n=e.detail===`Gelöscht`?[]:[`[data-session="${t}"]`],r=()=>this._focus(...n,`[data-day="${this._openDay}"]`);this._openSession=void 0,this._message=e.detail,this._where=`day`,await r(),await this._load(),this._gone=!1,await r()}_renderNav(e){return C`<nav class="weeknav">
        ${H(`prev-week`,`‹`,()=>this._go(-1),``,{aria:`Vorige Woche`})}
        <span class="label"
          >${Je(e.week_start,e.week_end,e.today)}</span
        >
        ${H(`next-week`,`›`,()=>this._go(1),``,{aria:`Nächste Woche`})}
        ${I(e.week_start,e.today)?T:H(`this-week`,`Heute`,()=>this._go(`today`))}
        <span class="end tools">
          ${this._navExtra()}
          ${H(`book-week`,`Woche buchen`,()=>this._toggleBooking())}
          ${H(`menu`,`⋯`,()=>this._menu=!this._menu,``,{aria:`CSV`,expanded:this._menu})}
        </span>
      </nav>
      ${this._menu?C`<arbeitszeit-week-menu
              .hass=${this.hass}
            ></arbeitszeit-week-menu>`:T}`}async _toggleBooking(e=!this._booking){this._booking=e,this._wantsBooking=!1,await this._focus(`arbeitszeit-week-booking input`,`[data-action=book-week]`)}_renderBooking(e){return this._booking?C`<arbeitszeit-week-booking
      .hass=${this.hass}
      .booking=${e.booking}
      @input=${this._typed}
      @change=${this._typed}
      @az-changed=${this._changed}
      @az-done=${e=>{this._toggleBooking(!1),e.detail?this._changed(e,`top`):this._message=``}}
    ></arbeitszeit-week-booking>`:T}_renderBooked({booking:e,week_end:t,today:n}){let r=e.recorded_h;if(!r&&e.booked_h===null)return C`<div data-booked>Nichts zu buchen</div>`;let i,a=e.booked_h??0,o=Math.round(e.open_h*60),s=o>0?`noch ${j(o/60)} zu buchen`:`${j(-o/60)} zu viel`;return i=o?C` · gebucht ${A(a)} ·
        <span class="whole">${s}</span>`:t<n&&e.booked_h!==null?C` · gebucht ${A(a)}
        <span role="img" aria-label="vollständig">✓</span>`:` · alles gebucht`,C`<div data-booked>
      <strong>${A(r)}</strong>&nbsp;h gearbeitet${i}
      ${this._booking?T:At(e.entries)}
    </div>`}_renderTotals(e){let t=Ke(e.totals);return C`<div class="totals">
      ${this._renderBooked(e)}
      ${t?C`<div class="meta" data-einsatz-part>${t}</div>`:T}
    </div>`}_status(e){return C`<div class="status" role="status" data-notice>
      ${e?this._message:``}
    </div>`}_renderAxis(e){let t=[];for(let n=6;n*60<=e.to;n+=6)n*60>=e.from&&t.push(n);return C`<div class="axis" aria-hidden="true">
      <span class="scale">
        ${t.map(t=>{let n=gn(t*60,e),r=n<5?0:n>95?100:50;return C`<span
            style="left:${n.toFixed(2)}%;transform:translateX(-${r}%)"
            >${t>24?t-24:t}</span
          >`})}
      </span>
    </div>`}_creditNote(e){let{credited_h:t,lasted_h:n}=e;return!this._data.crediting||e.kind!==`einsatz`||!e.confirmed?``:e.no_credit?`nicht angerechnet`:t===null?``:e.estimated?`geschätzt ${A(t)} h`:e.credit_date===null?``:n!==null&&Math.round(t*60)<Math.round(n*60)?`angerechnet ${A(t)} von ${A(n)}`:`angerechnet ${A(t)} h`}_renderSession(e){let t=this._openSession===e.id,n=e.end_date?F(e.date,e.end_date):0,r=e.breaks.length,i=bn(e)?` (offen)`:``,a=[`${bt[e.kind]}${e.confirmed?``:` (unbestätigt)`}`,this._creditNote(e),r?`${r} ${r===1?`Pause`:`Pausen`}${i}`:``,e.note];return C`<button
        type="button"
        class="row ${e.kind}"
        data-session=${e.id}
        aria-expanded=${t}
        @click=${()=>this._toggleSession(e.id)}
      >
        <strong
          >${e.start_time}–${e.end_time??`läuft`}${n?` (+${n} Tag${n>1?`e`:``})`:``}</strong
        >
        <span class="meta">${a.filter(Boolean).join(` · `)}</span>
        <span class="end" aria-hidden="true">✎</span>
      </button>
      ${t?C`<arbeitszeit-session-editor
              data-editor=${e.id}
              .hass=${this.hass}
              .session=${e}
              .crediting=${this._data.crediting}
              .today=${this._data.today}
              @az-changed=${this._changed}
              @az-done=${t=>this._closeSession(t,e.id)}
            ></arbeitszeit-session-editor>`:T}`}_renderDetail(e,t){return C`<div
      class="detail"
      data-detail=${e.date}
      @input=${this._typed}
      @change=${this._typed}
    >
      ${this._status(!t)}
      ${e.carried.map(e=>C`<p class="meta" data-carried>
            ${A(e.hours)} h${e.estimated?` (geschätzt)`:``} vom
            Einsatz am ${N(e.date)}, ${e.start_time} Uhr
          </p>`)}
      ${this._gone?C`<p class="warn" role="alert" data-gone>
              Diese Sitzung wurde inzwischen gelöscht oder verschoben.
            </p>`:T}
      ${q(e.sessions,e=>e.id,e=>this._renderSession(e))}
      <arbeitszeit-day-entry
        .hass=${this.hass}
        .day=${e}
        .today=${this._data.today}
        @az-done=${this._changed}
      ></arbeitszeit-day-entry>
    </div>`}view(e){let t=hn(e.days.flatMap(e=>e.blocks)),n=this._where===`top`||!e.days.some(e=>e.date===this._openDay);return C`<div class="az">
      ${this._renderNav(e)} ${this._renderBooking(e)} ${this._status(n)}
      ${this._renderTotals(e)} ${this._renderAxis(t)}
      ${q(e.days,e=>e.date,r=>C`${wn(r,e,t,this._openDay===r.date,()=>this._toggleDay(r.date))}
          ${this._openDay===r.date?this._renderDetail(r,n):T}`)}
      <div class="legend">
        <span><span class="key work" aria-hidden="true"></span> Arbeit</span>
        <span
          ><span class="key einsatz" aria-hidden="true"></span> Einsatz</span
        >
      </div>
    </div>`}static{this.styles=[pn,En]}};V([v()],Q.prototype,`_openDay`,void 0),V([v()],Q.prototype,`_openSession`,void 0),V([v()],Q.prototype,`_menu`,void 0),V([v()],Q.prototype,`_message`,void 0),V([v()],Q.prototype,`_where`,void 0),V([v()],Q.prototype,`_gone`,void 0),V([v()],Q.prototype,`_booking`,void 0);function Pn(e){let t=e.parentNode??e.host,n=t?Pn(t):[];return e instanceof Element?[e,...n]:n}var Fn=class extends Q{constructor(...e){super(...e),this._screen=`week`,this._scrolled=[],this.narrow=!1,this._barLock={until:0},this._sync=()=>{let e=history.state?.arbeitszeit??`week`;e!==this._screen&&(this._screen=e,e===`overview`&&this._returnToTile(),e===`week`&&this._returnHome())}}connectedCallback(){super.connectedCallback(),window.addEventListener(`popstate`,this._sync),window.addEventListener(`location-changed`,this._sync),history.state?.arbeitszeit===`detail`&&!this._list&&history.replaceState({...history.state,arbeitszeit:`week`},``),this._sync()}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener(`popstate`,this._sync),window.removeEventListener(`location-changed`,this._sync)}_step(e){history.pushState({...history.state,arbeitszeit:e},``),this._screen=e}_toTop(){for(let e of Pn(this))e.scrollTop=0}_openOverview(){let e=this._data;this._home=I(e.week_start,e.today)?void 0:e.week_start,this._step(`overview`),this._toTop(),this._focusHeading()}_focusHeading(){this.updateComplete.then(()=>this.renderRoot.querySelector(`h1`)?.focus({preventScroll:!0}))}async _openTile(e){this._scrolled=Pn(this).map(e=>[e,e.scrollTop]),this._tapped=e.week_start,this._step(`detail`),this._toTop(),await this._visit(e)}async _visit(e){if(this._typing()&&e.week_start!==this._data.week_start)return this._notice(`Erst speichern oder abbrechen.`);let t=!I(e.week_start,this._list.today)&&e.open_h!==0;await this._openWeek(e.week_start,t),this._screen===`detail`&&!this.renderRoot.querySelector(`arbeitszeit-week-booking`)&&this._focusHeading()}async _returnToTile(){await this.updateComplete;let e=this.renderRoot.querySelector(`arbeitszeit-overview`);await e?.updateComplete;for(let[e,t]of this._scrolled)e.scrollTop=t;this._tapped&&e?.focusWeek(this._tapped)}_returnHome(){let e=this._data;this._typing()||e&&this._atWeek(this._home)||(this._home?this._open({start:this._home,day:this._home}):this._go(`today`))}_navExtra(){return this._screen===`week`?H(`lookback`,`Rückblick`,()=>this._openOverview()):T}_renderSteps(e){if(this._screen!==`detail`)return T;let t=this._list&&Vt(this._list,e.week_start);return C`<div class="az steps">
      ${H(`to-overview`,`Zurück zum Rückblick`,()=>history.back())}
      ${t?H(`next-open`,`Nächste offene: ${Je(t.week_start,P(t.week_start,6),e.today)}`,()=>this._visit(t)):T}
    </div>`}async _send(e){await this._act(()=>this.hass.callWS(e)),await this.updateComplete}async _answer(e,t){await this._send({type:`arbeitszeit/answer_break`,break_id:e.id,deduct:t}),this.renderRoot.querySelector(`[data-break="${e.id}"]`)||await this._focus(`.questions button`,`[data-status]`)}async _reply({session_id:e,asked:t},n){await this._send({type:`arbeitszeit/answer_question`,answer:n,session_id:e,asked:t}),await this._focus(`[data-status]`)}async _fill({session_id:e,previous_id:t},n){await this._send({type:`arbeitszeit/answer_gap`,session_id:e,previous_id:t,work:n}),await this._focus(`[data-status]`)}_renderGap(e){return C`<div class="line" data-gap=${e.session_id}>
      <span>${e.times} nicht gezählt. War das Arbeit?</span>
      <span class="actions end">
        ${H(`war-arbeit`,`War Arbeit`,()=>this._fill(e,!0),`primary`)}
        ${H(`war-pause`,`War Pause`,()=>this._fill(e,!1))}
      </span>
    </div>`}_renderQuestion(e){let t=e.kind===`away`;return C`<div class="line" data-question=${e.kind}>
      <span
        >${t?`Weg seit ${e.since}. Arbeitszeit beenden?`:`Arbeitszeit läuft seit ${e.since}. Noch dabei?`}</span
      >
      <span class="actions end">
        ${t?C`${H(`stop-left`,`Als ich gegangen bin (${e.since})`,()=>this._reply(e,`stop_left`),`primary`)}
              ${H(`stop-now`,`Jetzt`,()=>this._reply(e,`stop_now`))}
              ${H(`continue`,`Weiterarbeiten`,()=>this._reply(e,`continue`))}`:C`${H(`continue`,`Weiterarbeiten`,()=>this._reply(e,`continue`),`primary`)}
              ${H(`stop-now`,`Jetzt beenden`,()=>this._reply(e,`stop_now`))}`}
      </span>
    </div>`}async _decide(e,t){await this._act(t),await this.updateComplete;let n=`[data-einsatz-question="${e.session_id}"]`;this.renderRoot.querySelector(n)||await this._focus(`[data-einsatz-question] button`,`[data-day="${e.date}"]`,`[data-action=menu]`)}async _askDelete(e,t){this._deleting=t?e:void 0;let n=t?`cancel-delete`:`delete-einsatz`;await this._focus(`[data-einsatz-question="${e}"] [data-action=${n}]`)}async _deleteCall(e){this._deleting=void 0,await this._decide(e,()=>this.hass.callService(`arbeitszeit`,`delete_session`,{session_id:e.session_id},void 0,!1))}_renderEinsatzQuestion(e,t){let n=F(e.date,t.today)>6?` ${M(e.date,t.today)}`:``,r=`${Ge(e.date)}${n} ${e.start_time}–${e.end_time}`;return C`<div class="line" data-einsatz-question=${e.session_id}>
      <span>Einsatz ${r} ist unbestätigt und zählt noch nicht.</span>
      <span class="actions end">
        <arbeitszeit-confirm-call
          .hass=${this.hass}
          .session=${e.session_id}
          label="Bestätigen"
          cls="primary"
          @az-changed=${()=>this._decide(e,async()=>{})}
        ></arbeitszeit-confirm-call>
        ${this._deleting===e.session_id?Dt(`delete`,`Wirklich löschen`,()=>this._deleteCall(e),()=>this._askDelete(e.session_id,!1)):H(`delete-einsatz`,`Löschen`,()=>this._askDelete(e.session_id,!0),`danger-text`)}
      </span>
    </div>`}_renderQuestions(e){let t=e.einsatz_questions.filter(e=>e.kind===`unconfirmed`),n=e.gaps;return!e.pending_breaks.length&&!e.question&&!n.length&&!t.length?T:C`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${e.question?this._renderQuestion(e.question):T}
      ${n.map(e=>this._renderGap(e))}
      ${t.map(t=>this._renderEinsatzQuestion(t,e))}
      ${e.pending_breaks.map(e=>C`<div class="line" data-break=${e.id}>
            <span
              >Pause ${M(e.date)} ${e.start_time}–${e.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${H(`deduct`,`Ja, abziehen`,()=>this._answer(e,!0),`primary`)}
              ${H(`keep`,`Nein, war Arbeit`,()=>this._answer(e,!1))}
            </span>
          </div>`)}
    </section>`}_renderPlanned({planned:e,today:t}){return e.length?C`<section class="box planned az" data-section="planned">
      <h2>Geplant</h2>
      ${e.map(({kind:e,first:n,last:r,days:i})=>{let a=r===n?``:`–${M(r,t)}`;return C`<button
        type="button"
        data-planned=${n}
        @click=${()=>this._open({start:n,day:n})}
      >
        ${yt[e]??e} ${M(n,t)}${a} · ${i}
        ${i===1?`Tag`:`Tage`}
      </button>`})}
    </section>`:T}render(){let e=this._data;return C`
      <div class="topbar">
        ${this._screen===`overview`?H(`close-overview`,`‹`,()=>history.back(),`back`,{aria:`Zurück`}):C`<ha-menu-button
                .hass=${this.hass}
                .narrow=${this.narrow}
              ></ha-menu-button>`}
        <h1 tabindex="-1">
          ${this._screen===`overview`?`Rückblick`:`Arbeitszeit`}
        </h1>
      </div>
      <main>
        ${this._screen!==`week`||this._list?C`<arbeitszeit-overview
                class="box"
                ?hidden=${this._screen!==`overview`}
                .hass=${this.hass}
                @az-overview=${e=>this._list=e.detail}
                @az-open=${e=>this._openTile(e.detail)}
              ></arbeitszeit-overview>`:T}
        <div ?hidden=${this._screen===`overview`}>
          ${e?this._renderSteps(e):T}
          ${W(this._actionError||this._error)}
          ${e?C`<section class="box current">
                    <arbeitszeit-status-bar
                      .hass=${this.hass}
                      .current=${e}
                      .reload=${this._reload}
                      .lock=${this._barLock}
                    ></arbeitszeit-status-bar>
                  </section>
                  ${this._renderQuestions(e)}
                  <arbeitszeit-open-calls
                    .hass=${this.hass}
                    .calls=${e.einsatz_questions.filter(e=>e.kind===`open`)}
                    .today=${e.today}
                    .reload=${()=>this._load()}
                  ></arbeitszeit-open-calls>
                  <section class="box">${this.view(e)}</section>
                  ${this._renderPlanned(e)}`:this._error?T:C`<p class="meta">Lädt …</p>`}
        </div>
      </main>
    `}static{this.styles=[...Q.styles,dn,s`
      :host {
        min-height: 100%;
        background: var(--primary-background-color);
        font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
      }
      .topbar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: 56px;
        padding: 0 12px;
        background: var(--app-header-background-color, var(--primary-color));
        color: var(--app-header-text-color, #fff);
      }
      .back {
        width: 44px;
        height: 44px;
        border: 0;
        background: none;
        color: inherit;
        font-size: 28px;
        cursor: pointer;
      }
      h1 {
        font-size: 20px;
        font-weight: 400;
        margin: 0;
      }
      h2 {
        font-size: 16px;
        margin: 0 0 8px;
      }
      main {
        max-width: 760px;
        margin: 0 auto;
        padding: 16px;
        box-sizing: border-box;
      }
      :host([narrow]) main {
        padding: 8px;
      }
      .box {
        background: var(--card-background-color, #fff);
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
        padding: 8px 0 0;
        margin-bottom: 12px;
        overflow: hidden;
      }
      arbeitszeit-open-calls {
        display: block;
      }
      arbeitszeit-overview.box {
        padding: 12px 8px;
      }
      .steps {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 12px;
      }
      .calls .fold,
      .calls .head {
        display: flex;
        width: 100%;
        justify-content: space-between;
        align-items: center;
        gap: 8px;
        text-align: left;
        border: 0;
        background: none;
        padding: 0 4px;
      }
      .calls .call {
        border-top: 1px solid var(--divider-color);
        padding: 4px 0;
      }
      .calls form {
        padding: 4px;
      }
      arbeitszeit-confirm-call {
        display: contents;
      }
      .questions .conflict {
        flex-basis: 100%;
      }
      .calls .done {
        flex-wrap: nowrap;
      }
      .calls .done .head {
        flex: 1;
        min-width: 0;
      }
      .current,
      .calls,
      .questions,
      .planned {
        padding: 12px;
      }
      .az.planned button {
        display: block;
        width: 100%;
        text-align: left;
        border: 0;
        padding: 0 4px;
        background: none;
      }
    `]}};V([v()],Fn.prototype,`_screen`,void 0),V([v()],Fn.prototype,`_list`,void 0),V([_({type:Boolean,reflect:!0})],Fn.prototype,`narrow`,void 0),V([v()],Fn.prototype,`_deleting`,void 0);var In=`Jan Feb Mär Apr Mai Jun Jul Aug Sep Okt Nov Dez`.split(` `),Ln=e=>new Date(e).toLocaleDateString(`de-DE`,{day:`numeric`,month:`long`,year:`numeric`,timeZone:`UTC`}),$=(e,t)=>e.reduce((e,n)=>e+t(n),0);function Rn(e,t){let n=/* @__PURE__ */ new Map;for(let r of e)n.set(t(r),[...n.get(t(r))??[],r]);return[...n]}var zn=class extends Y{constructor(...e){super(...e),this._older=!1}message(){return{type:`arbeitszeit/overview`}}accepts(e){return this._emit(`az-overview`,e),!0}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t}))}focusWeek(e){this.renderRoot.querySelector(`[data-week="${e}"]`)?.focus({preventScroll:!0})}_tile(e,t){let{word:n,spoken:r,style:i}=Ht(e,t),a=P(e.week_start,6),o=[e.week_start,a].map(e=>Number(e.slice(8)));return C`<button
      type="button"
      class="tile ${i}"
      data-week=${e.week_start}
      aria-label="${Je(e.week_start,a,t)}: ${r}"
      @click=${()=>this._emit(`az-open`,e)}
    >
      <span>${o[0]}.–${o[1]}.</span>
      <strong class=${n.length>8?`long`:``}>${n}</strong>
    </button>`}_head(e){let t=Bt(e),n=$(t,e=>Math.max(e.open_h,0)),r=$(t,e=>e.calls);return C`<div class="head">
      <div>
        <h2>
          ${t.length?`${t.length} ${t.length===1?`Woche`:`Wochen`} offen`:`Alles eingetragen`}
        </h2>
        <p class="meta">
          ${n?C`<span>${j(n)} fehlen</span>`:T}
          ${r?C`<span
                  >${r}
                  ${r===1?`Gutschrift fehlt`:`Gutschriften fehlen`}</span
                >`:T}
        </p>
      </div>
      ${t.length?H(`show-open`,`Ansehen`,()=>this._emit(`az-open`,t[0]),`primary`):T}
    </div>`}_months(e){let t=Rn(e.weeks,Ut).reverse(),n=Rn(e.weeks,e=>Ut(e).slice(0,4)),r=new Map(n),i=t[0]?.[0]??``,a=`${Number(i.slice(0,4))-1}${i.slice(4)}`,o=this._older?t:t.filter(([e])=>e>a);return C`${q(Rn(o,([e])=>e.slice(0,4)),([e])=>e,([t,n])=>{let i=r.get(t);return C`<div class="year" data-year=${t}>
            <span>${t}</span>
            <span
              >zu Hause
              <strong
                >${A($(i,e=>e.worked_h))}</strong
              ></span
            >
            <span
              >eingetragen
              <strong
                >${A($(i,e=>e.booked_h??0))}</strong
              ></span
            >
          </div>
          ${q(n,([e])=>e,([t,n])=>C`<div class="month" data-month=${t}>
                <span class="name"
                  >${In[Number(t.slice(5))-1]}<span class="meta hours"
                    >${Math.round($(n,e=>e.worked_h))} h</span
                  ></span
                >
                <div class="tiles">
                  ${q(n,e=>e.week_start,t=>this._tile(t,e.today))}
                </div>
              </div>`)}`})}
    ${o.length<t.length?H(`older`,`Ältere anzeigen`,()=>this._older=!0):T}`}render(){let e=this._data;return C`<div class="az">
      ${W(this._error)}
      ${e?C`${this._head(e)} ${this._months(e)}
              <p class="meta">
                Aufgezeichnet seit ${Ln(e.start_date)}
              </p>`:this._error?T:C`<p class="meta">Lädt …</p>`}
    </div>`}static{this.styles=[pn,En,s`
      .head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 8px;
        padding-bottom: 8px;
        border-bottom: 1px solid var(--divider-color);
      }
      h2 {
        font-size: 20px;
        font-weight: 500;
        margin: 0;
      }
      p {
        margin: 2px 0 0;
      }
      .head p span {
        margin-right: 12px;
        white-space: nowrap;
      }
      .year {
        display: flex;
        flex-wrap: wrap;
        gap: 4px 16px;
        padding: 4px 0;
      }
      .month {
        display: flex;
        gap: 4px;
        margin-bottom: 4px;
      }
      .name {
        flex: 0 0 40px;
        display: flex;
        flex-direction: column;
        justify-content: center;
      }
      .tiles {
        container-type: inline-size;
        flex: 1;
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 4px;
      }
      .az .tile {
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        min-width: 0;
        min-height: 44px;
        padding: 0;
        line-height: 1.2;
        font-size: 13px;
        border: 2px solid transparent;
        background: var(--az-neutral);
      }
      .tile strong {
        font-weight: 400;
        white-space: nowrap;
      }
      .tile .long {
        font-size: 11px;
      }
      @container (max-width: 250px) {
        .az .tile {
          font-size: 11px;
        }
        .tile .long {
          font-size: 9px;
        }
      }
      .az .tile.open,
      .az .tile.missing {
        border-color: var(--az-einsatz);
      }
      .tile.open strong,
      .tile.missing strong {
        font-weight: 700;
      }
      .az .tile.missing {
        background: var(--az-einsatz);
        color: #111;
      }
      .az .tile.now {
        border: 1px dashed var(--secondary-text-color);
        background: none;
      }
      .az .tile.off {
        background: none;
        color: var(--secondary-text-color);
      }
      [data-action="older"] {
        width: 100%;
      }
    `]}};V([v()],zn.prototype,`_older`,void 0),e(`arbeitszeit-overview`,zn),e(`arbeitszeit-panel`,Fn);