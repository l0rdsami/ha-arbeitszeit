var e=document.querySelector(`home-assistant`)!==null&&customElements.get(`ha-card`)===void 0;function t(t){e?customElements.whenDefined(`ha-card`).then(t):t()}function n(e,n){t(()=>{customElements.get(e)||customElements.define(e,n)})}var r=globalThis,i=r.ShadowRoot&&(r.ShadyCSS===void 0||r.ShadyCSS.nativeShadow)&&`adoptedStyleSheets`in Document.prototype&&`replace`in CSSStyleSheet.prototype,a=Symbol(),o=/* @__PURE__ */ new WeakMap,s=class{constructor(e,t,n){if(this._$cssResult$=!0,n!==a)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,t=this.t;if(i&&e===void 0){let n=t!==void 0&&t.length===1;n&&(e=o.get(t)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),n&&o.set(t,e))}return e}toString(){return this.cssText}},c=e=>new s(typeof e==`string`?e:e+``,void 0,a),l=(e,...t)=>new s(e.length===1?e[0]:t.reduce((t,n,r)=>t+(e=>{if(!0===e._$cssResult$)return e.cssText;if(typeof e==`number`)return e;throw Error(`Value passed to 'css' function must be a 'css' function result: `+e+`. Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.`)})(n)+e[r+1],e[0]),e,a),u=(e,t)=>{if(i)e.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let n of t){let t=document.createElement(`style`),i=r.litNonce;i!==void 0&&t.setAttribute(`nonce`,i),t.textContent=n.cssText,e.appendChild(t)}},d=i?e=>e:e=>e instanceof CSSStyleSheet?(e=>{let t=``;for(let n of e.cssRules)t+=n.cssText;return c(t)})(e):e,{is:f,defineProperty:p,getOwnPropertyDescriptor:m,getOwnPropertyNames:ee,getOwnPropertySymbols:te,getPrototypeOf:ne}=Object,re=globalThis,ie=re.trustedTypes,ae=ie?ie.emptyScript:``,oe=re.reactiveElementPolyfillSupport,h=(e,t)=>e,se={toAttribute(e,t){switch(t){case Boolean:e=e?ae:null;break;case Object:case Array:e=e==null?e:JSON.stringify(e)}return e},fromAttribute(e,t){let n=e;switch(t){case Boolean:n=e!==null;break;case Number:n=e===null?null:Number(e);break;case Object:case Array:try{n=JSON.parse(e)}catch{n=null}}return n}},ce=(e,t)=>!f(e,t),le={attribute:!0,type:String,converter:se,reflect:!1,useDefault:!1,hasChanged:ce};Symbol.metadata??=Symbol(`metadata`),re.litPropertyMetadata??=/* @__PURE__ */ new WeakMap;var g=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=le){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let n=Symbol(),r=this.getPropertyDescriptor(e,n,t);r!==void 0&&p(this.prototype,e,r)}}static getPropertyDescriptor(e,t,n){let{get:r,set:i}=m(this.prototype,e)??{get(){return this[t]},set(e){this[t]=e}};return{get:r,set(t){let a=r?.call(this);i?.call(this,t),this.requestUpdate(e,a,n)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??le}static _$Ei(){if(this.hasOwnProperty(h(`elementProperties`)))return;let e=ne(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(h(`finalized`)))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(h(`properties`))){let e=this.properties,t=[...ee(e),...te(e)];for(let n of t)this.createProperty(n,e[n])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[e,n]of t)this.elementProperties.set(e,n)}this._$Eh=/* @__PURE__ */ new Map;for(let[e,t]of this.elementProperties){let n=this._$Eu(e,t);n!==void 0&&this._$Eh.set(n,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let n=new Set(e.flat(1/0).reverse());for(let e of n)t.unshift(d(e))}else e!==void 0&&t.push(d(e));return t}static _$Eu(e,t){let n=t.attribute;return!1===n?void 0:typeof n==`string`?n:typeof e==`string`?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=/* @__PURE__ */ new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=/* @__PURE__ */ new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=/* @__PURE__ */ new Map,t=this.constructor.elementProperties;for(let n of t.keys())this.hasOwnProperty(n)&&(e.set(n,this[n]),delete this[n]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return u(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,n){this._$AK(e,n)}_$ET(e,t){let n=this.constructor.elementProperties.get(e),r=this.constructor._$Eu(e,n);if(r!==void 0&&!0===n.reflect){let i=(n.converter?.toAttribute===void 0?se:n.converter).toAttribute(t,n.type);this._$Em=e,i==null?this.removeAttribute(r):this.setAttribute(r,i),this._$Em=null}}_$AK(e,t){let n=this.constructor,r=n._$Eh.get(e);if(r!==void 0&&this._$Em!==r){let e=n.getPropertyOptions(r),i=typeof e.converter==`function`?{fromAttribute:e.converter}:e.converter?.fromAttribute===void 0?se:e.converter;this._$Em=r;let a=i.fromAttribute(t,e.type);this[r]=a??this._$Ej?.get(r)??a,this._$Em=null}}requestUpdate(e,t,n,r=!1,i){if(e!==void 0){let a=this.constructor;if(!1===r&&(i=this[e]),n??=a.getPropertyOptions(e),!((n.hasChanged??ce)(i,t)||n.useDefault&&n.reflect&&i===this._$Ej?.get(e)&&!this.hasAttribute(a._$Eu(e,n))))return;this.C(e,t,n)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(e,t,{useDefault:n,reflect:r,wrapped:i},a){n&&!(this._$Ej??=/* @__PURE__ */ new Map).has(e)&&(this._$Ej.set(e,a??t??this[e]),!0!==i||a!==void 0)||(this._$AL.has(e)||(this.hasUpdated||n||(t=void 0),this._$AL.set(e,t)),!0===r&&this._$Em!==e&&(this._$Eq??=/* @__PURE__ */ new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[e,t]of this._$Ep)this[e]=t;this._$Ep=void 0}let e=this.constructor.elementProperties;if(e.size>0)for(let[t,n]of e){let{wrapped:e}=n,r=this[t];!0!==e||this._$AL.has(t)||r===void 0||this.C(t,void 0,n,r)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(e=>e.hostUpdate?.()),this.update(t)):this._$EM()}catch(t){throw e=!1,this._$EM(),t}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=/* @__PURE__ */ new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(e){}firstUpdated(e){}};g.elementStyles=[],g.shadowRootOptions={mode:`open`},g[h(`elementProperties`)]=/* @__PURE__ */ new Map,g[h(`finalized`)]=/* @__PURE__ */ new Map,oe?.({ReactiveElement:g}),(re.reactiveElementVersions??=[]).push(`2.1.2`);var ue={attribute:!0,type:String,converter:se,reflect:!1,hasChanged:ce},de=(e=ue,t,n)=>{let{kind:r,metadata:i}=n,a=globalThis.litPropertyMetadata.get(i);if(a===void 0&&globalThis.litPropertyMetadata.set(i,a=/* @__PURE__ */ new Map),r===`setter`&&((e=Object.create(e)).wrapped=!0),a.set(n.name,e),r===`accessor`){let{name:r}=n;return{set(n){let i=t.get.call(this);t.set.call(this,n),this.requestUpdate(r,i,e,!0,n)},init(t){return t!==void 0&&this.C(r,void 0,e,t),t}}}if(r===`setter`){let{name:r}=n;return function(n){let i=this[r];t.call(this,n),this.requestUpdate(r,i,e,!0,n)}}throw Error(`Unsupported decorator location: `+r)};function _(e){return(t,n)=>typeof n==`object`?de(e,t,n):((e,t,n)=>{let r=t.hasOwnProperty(n);return t.constructor.createProperty(n,e),r?Object.getOwnPropertyDescriptor(t,n):void 0})(e,t,n)}function v(e){return _({...e,state:!0,attribute:!1})}var fe=globalThis,pe=e=>e,me=fe.trustedTypes,he=me?me.createPolicy(`lit-html`,{createHTML:e=>e}):void 0,ge=`$lit$`,y=`lit$${Math.random().toFixed(9).slice(2)}$`,_e=`?`+y,ve=`<${_e}>`,b=document,x=()=>b.createComment(``),S=e=>e===null||typeof e!=`object`&&typeof e!=`function`,ye=Array.isArray,be=e=>ye(e)||typeof e?.[Symbol.iterator]==`function`,xe=`[ 	
\f\r]`,C=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Se=/-->/g,Ce=/>/g,w=RegExp(`>|${xe}(?:([^\\s"'>=/]+)(${xe}*=${xe}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,`g`),we=/'/g,Te=/"/g,Ee=/^(?:script|style|textarea|title)$/i,T=(e=>(t,...n)=>({_$litType$:e,strings:t,values:n}))(1),E=Symbol.for(`lit-noChange`),D=Symbol.for(`lit-nothing`),De=/* @__PURE__ */ new WeakMap,O=b.createTreeWalker(b,129);function Oe(e,t){if(!ye(e)||!e.hasOwnProperty(`raw`))throw Error(`invalid template strings array`);return he===void 0?t:he.createHTML(t)}var ke=(e,t)=>{let n=e.length-1,r=[],i,a=t===2?`<svg>`:t===3?`<math>`:``,o=C;for(let t=0;t<n;t++){let n=e[t],s,c,l=-1,u=0;for(;u<n.length&&(o.lastIndex=u,c=o.exec(n),c!==null);)u=o.lastIndex,o===C?c[1]===`!--`?o=Se:c[1]===void 0?c[2]===void 0?c[3]!==void 0&&(o=w):(Ee.test(c[2])&&(i=RegExp(`</`+c[2],`g`)),o=w):o=Ce:o===w?c[0]===`>`?(o=i??C,l=-1):c[1]===void 0?l=-2:(l=o.lastIndex-c[2].length,s=c[1],o=c[3]===void 0?w:c[3]===`"`?Te:we):o===Te||o===we?o=w:o===Se||o===Ce?o=C:(o=w,i=void 0);let d=o===w&&e[t+1].startsWith(`/>`)?` `:``;a+=o===C?n+ve:l>=0?(r.push(s),n.slice(0,l)+ge+n.slice(l)+y+d):n+y+(l===-2?t:d)}return[Oe(e,a+(e[n]||`<?>`)+(t===2?`</svg>`:t===3?`</math>`:``)),r]},Ae=class e{constructor({strings:t,_$litType$:n},r){let i;this.parts=[];let a=0,o=0,s=t.length-1,c=this.parts,[l,u]=ke(t,n);if(this.el=e.createElement(l,r),O.currentNode=this.el.content,n===2||n===3){let e=this.el.content.firstChild;e.replaceWith(...e.childNodes)}for(;(i=O.nextNode())!==null&&c.length<s;){if(i.nodeType===1){if(i.hasAttributes())for(let e of i.getAttributeNames())if(e.endsWith(ge)){let t=u[o++],n=i.getAttribute(e).split(y),r=/([.?@])?(.*)/.exec(t);c.push({type:1,index:a,name:r[2],strings:n,ctor:r[1]===`.`?Ne:r[1]===`?`?Pe:r[1]===`@`?Fe:A}),i.removeAttribute(e)}else e.startsWith(y)&&(c.push({type:6,index:a}),i.removeAttribute(e));if(Ee.test(i.tagName)){let e=i.textContent.split(y),t=e.length-1;if(t>0){i.textContent=me?me.emptyScript:``;for(let n=0;n<t;n++)i.append(e[n],x()),O.nextNode(),c.push({type:2,index:++a});i.append(e[t],x())}}}else if(i.nodeType===8){if(i.data===_e)c.push({type:2,index:a});else{let e=-1;for(;(e=i.data.indexOf(y,e+1))!==-1;)c.push({type:7,index:a}),e+=y.length-1}}a++}}static createElement(e,t){let n=b.createElement(`template`);return n.innerHTML=e,n}};function k(e,t,n=e,r){if(t===E)return t;let i=r===void 0?n._$Cl:n._$Co?.[r],a=S(t)?void 0:t._$litDirective$;return i?.constructor!==a&&(i?._$AO?.(!1),a===void 0?i=void 0:(i=new a(e),i._$AT(e,n,r)),r===void 0?n._$Cl=i:(n._$Co??=[])[r]=i),i!==void 0&&(t=k(e,i._$AS(e,t.values),i,r)),t}var je=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:n}=this._$AD,r=(e?.creationScope??b).importNode(t,!0);O.currentNode=r;let i=O.nextNode(),a=0,o=0,s=n[0];for(;s!==void 0;){if(a===s.index){let t;s.type===2?t=new Me(i,i.nextSibling,this,e):s.type===1?t=new s.ctor(i,s.name,s.strings,this,e):s.type===6&&(t=new Ie(i,this,e)),this._$AV.push(t),s=n[++o]}a!==s?.index&&(i=O.nextNode(),a++)}return O.currentNode=b,r}p(e){let t=0;for(let n of this._$AV)n!==void 0&&(n.strings===void 0?n._$AI(e[t]):(n._$AI(e,n,t),t+=n.strings.length-2)),t++}},Me=class e{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,n,r){this.type=2,this._$AH=D,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=n,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=k(this,e,t),S(e)?e===D||e==null||e===``?(this._$AH!==D&&this._$AR(),this._$AH=D):e!==this._$AH&&e!==E&&this._(e):e._$litType$===void 0?e.nodeType===void 0?be(e)?this.k(e):this._(e):this.T(e):this.$(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==D&&S(this._$AH)?this._$AA.nextSibling.data=e:this.T(b.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:n}=e,r=typeof n==`number`?this._$AC(e):(n.el===void 0&&(n.el=Ae.createElement(Oe(n.h,n.h[0]),this.options)),n);if(this._$AH?._$AD===r)this._$AH.p(t);else{let e=new je(r,this),n=e.u(this.options);e.p(t),this.T(n),this._$AH=e}}_$AC(e){let t=De.get(e.strings);return t===void 0&&De.set(e.strings,t=new Ae(e)),t}k(t){ye(this._$AH)||(this._$AH=[],this._$AR());let n=this._$AH,r,i=0;for(let a of t)i===n.length?n.push(r=new e(this.O(x()),this.O(x()),this,this.options)):r=n[i],r._$AI(a),i++;i<n.length&&(this._$AR(r&&r._$AB.nextSibling,i),n.length=i)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let t=pe(e).nextSibling;pe(e).remove(),e=t}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},A=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,n,r,i){this.type=1,this._$AH=D,this._$AN=void 0,this.element=e,this.name=t,this._$AM=r,this.options=i,n.length>2||n[0]!==``||n[1]!==``?(this._$AH=Array(n.length-1).fill(/* @__PURE__ */ new String),this.strings=n):this._$AH=D}_$AI(e,t=this,n,r){let i=this.strings,a=!1;if(i===void 0)e=k(this,e,t,0),a=!S(e)||e!==this._$AH&&e!==E,a&&(this._$AH=e);else{let r=e,o,s;for(e=i[0],o=0;o<i.length-1;o++)s=k(this,r[n+o],t,o),s===E&&(s=this._$AH[o]),a||=!S(s)||s!==this._$AH[o],s===D?e=D:e!==D&&(e+=(s??``)+i[o+1]),this._$AH[o]=s}a&&!r&&this.j(e)}j(e){e===D?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??``)}},Ne=class extends A{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===D?void 0:e}},Pe=class extends A{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==D)}},Fe=class extends A{constructor(e,t,n,r,i){super(e,t,n,r,i),this.type=5}_$AI(e,t=this){if((e=k(this,e,t,0)??D)===E)return;let n=this._$AH,r=e===D&&n!==D||e.capture!==n.capture||e.once!==n.once||e.passive!==n.passive,i=e!==D&&(n===D||r);r&&this.element.removeEventListener(this.name,this,n),i&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH==`function`?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},Ie=class{constructor(e,t,n){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=n}get _$AU(){return this._$AM._$AU}_$AI(e){k(this,e)}},Le={M:ge,P:y,A:_e,C:1,L:ke,R:je,D:be,V:k,I:Me,H:A,N:Pe,U:Fe,B:Ne,F:Ie};(0,fe.litHtmlPolyfillSupport)?.(Ae,Me),(fe.litHtmlVersions??=[]).push(`3.3.3`);var Re=(e,t,n)=>{let r=n?.renderBefore??t,i=r._$litPart$;if(i===void 0){let e=n?.renderBefore??null;r._$litPart$=i=new Me(t.insertBefore(x(),e),e,void 0,n??{})}return i._$AI(e),i},ze=globalThis,j=class extends g{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=Re(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return E}};j._$litElement$=!0,j.finalized=!0,ze.litElementHydrateSupport?.({LitElement:j}),(0,ze.litElementPolyfillSupport)?.({LitElement:j}),(ze.litElementVersions??=[]).push(`4.2.2`);var Be=[`Mo`,`Di`,`Mi`,`Do`,`Fr`,`Sa`,`So`],Ve=[`Montag`,`Dienstag`,`Mittwoch`,`Donnerstag`,`Freitag`,`Samstag`,`Sonntag`],He=[`Januar`,`Februar`,`März`,`April`,`Mai`,`Juni`,`Juli`,`August`,`September`,`Oktober`,`November`,`Dezember`],Ue=e=>String(e).padStart(2,`0`);function We(e){return Math.round(e*60)}function M(e){let t=Math.abs(We(e)),n=`${Math.floor(t/60)}:${Ue(t%60)}`;return We(e)<0?`−${n}`:n}var N=e=>`${M(e)}\u00a0h`;function Ge(e){return Be[e]??``}function P(e,t){let[n,r,i]=e.split(`-`);return`${i}.${r}.${t===void 0||n===t.slice(0,4)?``:n}`}function Ke(e){let{worked_h:t,credit_h:n,estimated_h:r,target_h:i}=e;if(!n)return i?`von ${N(i)} Soll`:``;let a=t+n;return`Mit Einsatz ${i?`${M(a)} von ${N(i)}`:N(a)}${r?` · davon ${N(r)} geschätzt`:``}`}function qe(e){let[t,n,r]=e.split(`-`).map(Number);return(new Date(Date.UTC(t,n-1,r)).getUTCDay()+6)%7}function F(e){return Ve[qe(e)]}function Je(e,t,n){let[r,i]=[e,t].map(e=>e.split(`-`).map(Number)),a=e=>He[e[1]-1],o=r[1]===i[1]?`${r[2]}.`:`${r[2]}. ${a(r)}`,s=r[1]===i[1]?`–`:` – `,c=t.slice(0,4)===n.slice(0,4)?``:` ${i[0]}`;return`${o}${s}${i[2]}. ${a(i)}${c}`}var Ye=864e5,Xe=e=>{let[t,n,r]=e.split(`-`).map(Number);return Date.UTC(t,n-1,r)};function I(e,t){return new Date(Xe(e)+t*Ye).toISOString().slice(0,10)}function L(e,t){return Math.round((Xe(t)-Xe(e))/Ye)}function Ze(e,t){return I(e,7*t)}function R(e,t){return t>=e&&t<Ze(e,1)}var Qe=/^(\d{1,2})[:.]?(\d{2})$/,$e=/^\d{1,2}$/;function z(e){let t=e.trim();if($e.test(t))return Number(t)>23?null:`${t.padStart(2,`0`)}:00`;let[,n,r]=Qe.exec(t)??[];return!r||Number(n)>23||Number(r)>59?null:`${n.padStart(2,`0`)}:${r}`}var et=/^([+-])?(\d+):(\d{2})$/,tt=/^([+-])?(?:(\d+)(?:[.,](\d+))?|[.,](\d+))$/;function B(e){let t=e.trim().replace(`−`,`-`),n=et.exec(t);if(n){let e=n[1]===`-`?-1:1;return Number(n[3])>59?null:e*(Number(n[2])*60+Number(n[3]))}let r=tt.exec(t);if(!r)return null;let[,i,a=`0`,o,s]=r,c=o??s??`0`,l=10n**BigInt(c.length),u=(BigInt(c)*120n+l)/(2n*l),d=Number(BigInt(a)*60n+u);return i===`-`?-d:d}function nt(e,t=1/0){let n=B(e);if(n===null||n<0||n>t*60)return null;let r=M(n/60);return r===e.trim()?null:r}function rt(e){return z(e)!==null}function it(e,t,n){return n<t?I(e,1):e}var at=(e,t)=>e===void 0?t:z(e)??e;function ot(e,t){let n=e.end_date===null?void 0:L(e.date,e.end_date),r=t.startDay??0,i=t.end!==void 0&&rt(t.end)&&at(t.end,``)<at(t.start,e.start_time),a=i&&(n===void 0||n===r),o=!i&&t.end!==void 0&&rt(t.end)&&n===r+1&&(e.end_time??``)<e.start_time?r:n??r;return{start:r,end:t.endDay??(a?r+1:o),stored:n??0,before:i}}function st(e,t){let n={},r=ot(e,t),i=(t,n)=>`${I(e.date,t)} ${n}:00`;if(t.start!==void 0||t.startDay!==void 0){let a=i(r.start,at(t.start,e.start_time));a!==i(0,e.start_time)&&(n.start=a)}if(t.end!==void 0||t.endDay!==void 0){let a=at(t.end,e.end_time??``),o=i(r.end,a),s=e.end_time===null?``:i(r.stored,e.end_time);a!==``&&o!==s&&(n.end=o)}t.note!==void 0&&t.note!==e.note&&(n.note=t.note),t.credit===e.no_credit&&(n.no_credit=!t.credit);let a=t.hours?.trim();return a!==void 0&&a!==ut(e.employer_minutes)&&(a===``?n.clear_employer_credit=!0:n.employer_credit_hours=a,a&&t.credit!==void 0&&(n.no_credit=!t.credit)),a&&t.credit===void 0&&e.no_credit&&(n.no_credit=!1),n}function ct(e,t){let n=st(e,t);return`start`in n||`end`in n}function lt(e,t,n){let r=z(t),i=z(n);if(r===null||i===null)return null;let a=e=>Number(e.slice(0,2))*60+Number(e.slice(3)),o=e*1440+a(i)-a(r);return o>0?M(o/60):null}function ut(e){return e===null?``:M(e/60)}var dt=`arbeitszeit`,ft=`Validation error: `;function pt(e,t){if(typeof e==`string`&&e)return e;if(e instanceof Error&&e.message)return e.message;if(typeof e==`object`&&e){let n=e;if(t&&n.translation_domain===dt&&typeof n.translation_key==`string`){let e=t(`component.${dt}.exceptions.${n.translation_key}.message`,n.translation_placeholders??{});if(e)return e}if(typeof n.message==`string`&&n.message)return n.message.startsWith(ft)?n.message.slice(18):n.message}return`Unbekannter Fehler`}var mt=(e,t)=>e===null||t===null?``:`${e} ${t}:00`,ht={start:{label:`Der Beginn wurde`,draft:[`start`,`startDay`],opened:e=>mt(e.date,e.start_time)},end:{label:`Das Ende wurde`,draft:[`end`,`endDay`],opened:e=>mt(e.end_date,e.end_time)},note:{label:`Die Notiz wurde`,draft:[`note`],opened:e=>e.note},no_credit:{label:`Die Anrechnung wurde`,draft:[`credit`],opened:e=>e.no_credit},employer_minutes:{label:`Die Stunden laut Arbeitgeber wurden`,draft:[`hours`],opened:e=>e.employer_minutes}},gt=e=>ht[e].draft,_t=e=>e in ht?e:`employer_minutes`,vt=(e,t,n)=>Object.fromEntries(Object.keys(t).map(_t).map(t=>[t,t in n?n[t]:ht[t].opened(e)]));function yt(e,t){return e===`employer_minutes`?t.clear_employer_credit?null:t.employer_credit_hours:t[e]}function bt(e,t,n){if(t===`start`||t===`end`){let t=String(n);if(t===``)return`leer`;let r=t.slice(0,10),i=t.slice(11,16);return r===e.date?i:`${F(r)} ${i}`}return t===`note`?`„${String(n)}“`:t===`no_credit`?n?`nicht anrechnen`:`anrechnen`:n===null||n===``?`leer`:typeof n==`number`?M(n/60):String(n)}var xt=(e,t)=>`${ht[t.field].label} inzwischen auf ${bt(e,t.field,t.stored)} geändert.`,St={urlaub:`Urlaub`,krank:`Krank`,gleittag:`Gleittag`,buerotag:`Bürotag`,sonstiges:`Sonstiges`},Ct={work:`Arbeit`,einsatz:`Einsatz`},wt=`Gelöscht`;function V(e,t,n,r){var i=arguments.length,a=i<3?t:r===null?r=Object.getOwnPropertyDescriptor(t,n):r,o;if(typeof Reflect==`object`&&typeof Reflect.decorate==`function`)a=Reflect.decorate(e,t,n,r);else for(var s=e.length-1;s>=0;s--)(o=e[s])&&(a=(i<3?o(a):i>3?o(t,n,a):o(t,n))||a);return i>3&&a&&Object.defineProperty(t,n,a),a}var H=(e,t,n,r=``)=>T`<button type="button" class=${r} data-action=${e} @click=${n}>
    ${t}
  </button>`;function U(e,t,n,r,{type:i=`text`,mode:a=`text`,placeholder:o=``,cls:s=``,aria:c=``}={}){return T`<label class="field ${s}"
    >${t}
    <input
      type=${i}
      inputmode=${a}
      placeholder=${o}
      autocomplete="off"
      aria-label=${c||D}
      data-field=${e}
      .value=${n}
      @input=${e=>r(e.target.value)}
  /></label>`}function Tt(e,t,n,r,{placeholder:i=``,cls:a=``,max:o=1/0,aria:s=``}={}){let c=nt(n,o);return T`<div class="hours ${a}">
    ${U(e,t,n,r,{placeholder:i,aria:s})}
    ${c===null?D:T`<span class="meta" data-preview>= ${c} h</span>`}
  </div>`}function Et(e){let{value:t,selectionStart:n,selectionEnd:r}=e,i=t.replace(/[,.]/g,`:`);return i===t?t:(e.value=i,e.setSelectionRange(n,r),i)}var Dt=(e,t,n,r)=>T`<label class="field time"
    >${t}
    <input
      type="text"
      inputmode="numeric"
      placeholder="HH:MM"
      autocomplete="off"
      data-field=${e}
      .value=${n}
      @input=${e=>r(Et(e.target))}
      @blur=${e=>{let t=e.target,n=z(t.value);n!==null&&n!==t.value&&queueMicrotask(()=>{t.isConnected&&(t.value=n,r(n))})}}
  /></label>`,Ot=(e,t,n,r)=>T`<label class="check"
    ><input
      type="checkbox"
      data-field=${e}
      .checked=${n}
      @change=${e=>r(e.target.checked)}
    />
    ${t}</label
  >`,kt=(e,t,n,r,i)=>T`<label class="field"
    >${t}
    <select
      data-field=${e}
      @change=${e=>i(e.target.value)}
    >
      ${Object.entries(n).map(([e,t])=>T`<option value=${e} ?selected=${e===r}>
            ${t}
          </option>`)}
    </select></label
  >`,At=(e,t,n,r)=>T`${H(`confirm-${e}`,t,n,`danger`)}
  ${H(`cancel-${e}`,`Nein`,r)}`,jt=(e,t,n,r,i)=>T`<div class="conflict" role="alert" tabindex="-1" data-conflict=${e}>
    <p>${t}</p>
    <div class="actions">
      ${H(`keep-mine`,`Meinen Wert speichern (${n})`,()=>i(!0),`primary`)}
      ${H(`take-stored`,`${r} übernehmen`,()=>i(!1))}
    </div>
  </div>`,Mt=e=>e===null?D:T`<p class="meta" data-duration>Dauer ${e} h</p>`,W=e=>e?T`<div class="error" data-error role="alert">${e}</div>`:D,Nt=e=>e.length?T`<ul class="entries" data-entries>
        ${e.map(e=>T`<li>${e}</li>`)}
      </ul>`:D,Pt=`Bitte die Uhrzeit als HH:MM eingeben.`,Ft=720,It=e=>e!==null&&B(e)>Ft?e:null,Lt=/* @__PURE__ */ new WeakMap,Rt=0;function zt(e){let t=[...e.querySelectorAll(`.conflict`)];Rt++;for(let e of t)Lt.has(e)||Lt.set(e,Rt);let n=Math.max(...t.map(e=>Lt.get(e))),r=t.find(e=>Lt.get(e)===n);for(let e of t)e.toggleAttribute(`data-next`,e===r)}var Bt=e=>`${Ct[e.kind]} ${e.start_time}–${e.end_time??`läuft`}`,G=class extends j{constructor(...e){super(...e),this.backTo=`[data-action=save]`,this._sending=!1,this._keep=!1,this._edited=()=>{this._error=void 0,this._question=void 0}}createRenderRoot(){return this.addEventListener(`input`,this._edited),this.addEventListener(`change`,this._edited),this}updated(){zt(this.getRootNode())}refusal(e){return pt(e,(e,t)=>this.hass.localize(e,t))}async send(e){if(this._sending)return!1;this._sending=!0,this._error=this._errorKey=void 0;try{return await e(),!0}catch(e){return this._error=this.refusal(e),this._errorKey=e.translation_key,!1}finally{this._sending=!1}}service(e,t){return this.hass.callService(`arbeitszeit`,e,t,void 0,!1)}async _overlapping(e){try{return(await this.hass.callWS({type:`arbeitszeit/overlaps`,...e})).sessions??[]}catch(e){this._error=this.refusal(e)}}async guard(e,t,n){if(this._question=void 0,e)this._question={long:e,next:()=>this.guard(null,t,n)};else{let e=t?await this._overlapping(t):[];if(!e)return;if(!e.length)return void await n();this._question={sessions:e,next:n}}await this.focusOn(`.conflict button`)}renderQuestion(){let e=this._question;if(!e)return D;let t=()=>(this._question=void 0,e.next()),n=`long`in e,r=H(`keep-editing`,`Abbrechen`,()=>{this._edited(),this.focusOn(this.backTo)});return T`<div
      class="conflict"
      role="alert"
      data-long=${n||D}
      data-overlap=${!n||D}
    >
      <p>
        ${`long`in e?`Die Arbeit dauert ${e.long} h. So speichern?`:`Überschneidet sich mit ${e.sessions.map(Bt).join(`, `)}. Diese Zeit zählt doppelt. Trotzdem speichern?`}
      </p>
      <div class="actions">
        ${H(n?`save-long`:`save-anyway`,n?`So speichern`:`Trotzdem speichern`,t,`primary`)}
        ${r}
      </div>
    </div>`}renderForm(e,t,n,{label:r=``,clashes:i=D,end:a=D}={}){return T`<form
      class="editor"
      aria-label=${r||D}
      @submit=${t=>{t.preventDefault(),e()}}
    >
      ${n} ${W(this._error)} ${this.renderQuestion()} ${i}
      <div class="actions" ?hidden=${!!this._question}>
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${H(`cancel`,`Abbrechen`,t)} ${a}
      </div>
    </form>`}async settle(e,t,n){if(e||this.emit(`az-changed`),this._keep||=e,t)return this.focusOn(`[data-conflict="${t}"]`);if(!this._keep)return this.focusOn(`[data-action=save]`);this._keep=!1,await n()}get dirty(){return!1}async focusOn(e){await this.updateComplete,this.querySelector(e)?.focus()}emit(e,t=``){this.dispatchEvent(new CustomEvent(e,{detail:t}))}};V([_({attribute:!1})],G.prototype,`hass`,void 0),V([v()],G.prototype,`_error`,void 0),V([v()],G.prototype,`_question`,void 0);var Vt=class extends G{constructor(...e){super(...e),this.backTo=`[data-action=confirm-einsatz]`}_confirm(){let e={session_id:this.session,confirm:!0};return this.guard(null,e,async()=>{let e={type:`arbeitszeit/confirm_session`,session_id:this.session},t=await this.send(()=>this.hass.callWS(e));this.emit(`az-changed`,t?`Bestätigt`:``)})}render(){return T`${this._question?D:H(`confirm-einsatz`,this.label,()=>this._confirm(),this.cls)}
    ${W(this._error)} ${this.renderQuestion()}`}};V([_({attribute:!1})],Vt.prototype,`session`,void 0),V([_()],Vt.prototype,`label`,void 0),V([_()],Vt.prototype,`cls`,void 0),n(`arbeitszeit-confirm-call`,Vt);var Ht=(e,t)=>!R(e.week_start,t)&&(e.open_h!==0||e.calls>0),Ut=({weeks:e,today:t})=>e.filter(e=>Ht(e,t)).reverse();function Wt(e,t){let n=Ut(e).filter(e=>e.week_start!==t);return n.find(e=>e.week_start<t)??n[0]}function Gt(e,t){let n=!e.worked_h&&e.booked_h===null;if(R(e.week_start,t))return{word:`läuft`,spoken:`laufende Woche`,style:`now`};if(e.worked_h&&e.booked_h===null)return{word:`fehlt`,spoken:`fehlt`,style:`missing`};if(e.open_h){let t=`${e.open_h>0?``:`+`}${M(-e.open_h)}`;return{word:t,spoken:`${t} Stunden`,style:`open`}}if(e.calls)return{word:`Einsatz`,spoken:`Einsatz offen`,style:`open`};if(n&&e.off){let t=e.off===`frei`?`frei`:St[e.off]??e.off;return{word:t,spoken:t,style:`off`}}return n?{word:`–`,spoken:`keine Arbeit`,style:`off`}:{word:`✓`,spoken:`eingetragen`,style:`done`}}var Kt=e=>I(e.week_start,4).slice(0,7),qt={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},Jt=e=>(...t)=>({_$litDirective$:e,values:t}),Yt=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,n){this._$Ct=e,this._$AM=t,this._$Ci=n}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}},{I:Xt}=Le,Zt=e=>e,Qt=()=>document.createComment(``),$t=(e,t,n)=>{let r=e._$AA.parentNode,i=t===void 0?e._$AB:t._$AA;if(n===void 0)n=new Xt(r.insertBefore(Qt(),i),r.insertBefore(Qt(),i),e,e.options);else{let t=n._$AB.nextSibling,a=n._$AM,o=a!==e;if(o){let t;n._$AQ?.(e),n._$AM=e,n._$AP!==void 0&&(t=e._$AU)!==a._$AU&&n._$AP(t)}if(t!==i||o){let e=n._$AA;for(;e!==t;){let t=Zt(e).nextSibling;Zt(r).insertBefore(e,i),e=t}}}return n},K=(e,t,n=e)=>(e._$AI(t,n),e),en={},tn=(e,t=en)=>e._$AH=t,nn=e=>e._$AH,rn=e=>{e._$AR(),e._$AA.remove()},an=(e,t,n)=>{let r=/* @__PURE__ */ new Map;for(let i=t;i<=n;i++)r.set(e[i],i);return r},q=Jt(class extends Yt{constructor(e){if(super(e),e.type!==qt.CHILD)throw Error(`repeat() can only be used in text expressions`)}dt(e,t,n){let r;n===void 0?n=t:t!==void 0&&(r=t);let i=[],a=[],o=0;for(let t of e)i[o]=r?r(t,o):o,a[o]=n(t,o),o++;return{values:a,keys:i}}render(e,t,n){return this.dt(e,t,n).values}update(e,[t,n,r]){let i=nn(e),{values:a,keys:o}=this.dt(t,n,r);if(!Array.isArray(i))return this.ut=o,a;let s=this.ut??=[],c=[],l,u,d=0,f=i.length-1,p=0,m=a.length-1;for(;d<=f&&p<=m;)if(i[d]===null)d++;else if(i[f]===null)f--;else if(s[d]===o[p])c[p]=K(i[d],a[p]),d++,p++;else if(s[f]===o[m])c[m]=K(i[f],a[m]),f--,m--;else if(s[d]===o[m])c[m]=K(i[d],a[m]),$t(e,c[m+1],i[d]),d++,m--;else if(s[f]===o[p])c[p]=K(i[f],a[p]),$t(e,i[d],i[f]),f--,p++;else if(l===void 0&&(l=an(o,p,m),u=an(s,d,f)),l.has(s[d])){if(l.has(s[f])){let t=u.get(o[p]),n=t===void 0?null:i[t];if(n===null){let t=$t(e,i[d]);K(t,a[p]),c[p]=t}else c[p]=K(n,a[p]),$t(e,i[d],n),i[t]=null;p++}else rn(i[f]),f--}else rn(i[d]),d++;for(;p<=m;){let t=$t(e,c[m+1]);K(t,a[p]),c[p++]=t}for(;d<=f;){let e=i[d++];e!==null&&rn(e)}return this.ut=o,tn(e,c),E}}),on=600,sn=e=>`${+!!e.form_handed_in} ${e.date} ${e.start_time}`,cn=(e,t,n)=>e?[`${e} ${e===1?t:n}`]:[],J=class extends G{constructor(...e){super(...e),this._unfolded=!1,this._done={},this._hours={},this._order=[],this._answered=0}disconnectedCallback(){super.disconnectedCallback(),this._fold(!1)}_fold(e){this._unfolded=e,this._row=void 0,this._done={},this._order=[],this._error=void 0}_tap(e){Date.now()-this._answered>=on&&e()}async _write(e,t,n){let r,i=await this.send(async()=>{r=await this.hass.callWS({type:`arbeitszeit/save_session`,session_id:e,...t,shown:n})});return await this.reload(),this._answered=Date.now(),i?!r?.conflicts?.length:void 0}async _change(e,t,n,r,i){let a=e.session_id,o=e.shown,s=await this._write(a,n,o);if(s===!1&&(this._error=`Inzwischen geändert, nicht gespeichert.`),!s)return;let c={...o,...i};this._done={...this._done,[a]:{call:e,words:t,back:r,shown:c}},this._row=void 0,delete this._hours[a],await this.focusOn(`[data-einsatz-question="${a}"] [data-action=undo]`)}async _undo(e){let{back:t,shown:n}=this._done[e],r=await this._write(e,t,n);if(r===void 0)return;r||(this._error=`Inzwischen geändert, nicht zurückgenommen.`);let i={...this._done};delete i[e],this._done=i,await this.focusOn(`[data-einsatz-question="${e}"] .head`)}_credit(e){let t=this._hours[e.session_id]?.trim();if(!t)return;let n=B(t);this._change(e,`${n===null?t:M(n/60)} h gespeichert`,{employer_credit_hours:t},{clear_employer_credit:!0,no_credit:!1},{employer_minutes:n})}_none(e){return this._change(e,`Nicht angerechnet`,{no_credit:!0},{no_credit:!1},{no_credit:!0})}_handIn(e,t){let n=e=>e?{form_handed_in:e}:{clear_form_handed_in:!0};return this._change(e,t?`Abgegeben`:`Formular wieder offen`,n(t),n(e.form_handed_in),{form_handed_in:t})}_status(e){return e.form_handed_in===null?`Formular offen`:`Gutschrift offen seit ${P(e.form_handed_in,this.today)}`}_span(e){return`${Ge(qe(e.date))} ${P(e.date,this.today)} ${e.start_time}–${e.end_time}`}_renderForm(e){let t=e.session_id;return T`<form
      class="actions"
      @submit=${t=>{t.preventDefault(),this._tap(()=>this._credit(e))}}
    >
      ${Tt(`credit-${t}`,`Stunden laut Arbeitgeber`,this._hours[t]??``,e=>this._hours={...this._hours,[t]:e},{placeholder:`z. B. 1:30`,aria:`Gutschrift für ${this._span(e)}`})}
      <button
        type="submit"
        data-action="save-credit"
        ?disabled=${!this._hours[t]?.trim()}
      >
        Speichern
      </button>
      ${e.form_handed_in===null?H(`handed-in`,`Abgegeben`,()=>this._tap(()=>this._handIn(e,this.today))):H(`not-handed-in`,`Doch nicht abgegeben`,()=>this._tap(()=>this._handIn(e,null)))}
      ${H(`credit-none`,`Nicht angerechnet`,()=>this._tap(()=>this._none(e)))}
      <span class="meta">geschätzt ${N(e.estimate_h)}</span>
    </form>`}_renderCall(e){let t=this.calls.find(t=>t.session_id===e),n=this._done[e],r=t??n.call,i=this._row===e,a=()=>this._tap(()=>this._row=i?void 0:e),o=n?T`<span role="status">${n.words}</span>`:this._status(r),s=t?T`<button
          type="button"
          class="head"
          aria-expanded=${i}
          @click=${a}
        >
          <span>${this._span(r)} · ${o}</span>
        </button>`:T`<div class="head">
          <span>${this._span(r)} · ${o}</span>
        </div>`;return T`<div class="call" data-call=${e} data-einsatz-question=${e}>
      ${n?T`<div class="line done">
              ${s}
              ${H(`undo`,`Rückgängig`,()=>this._tap(()=>this._undo(e)))}
            </div>`:s}
      ${t&&i?this._renderForm(t):D}
    </div>`}render(){let e=Object.values(this._done);if(!this.calls.length&&!e.length)return D;let t=this.calls.filter(e=>e.form_handed_in===null).length,n=[...cn(t,`Formular offen`,`Formulare offen`),...cn(this.calls.length-t,`Gutschrift offen`,`Gutschriften offen`)],r=new Map([...this.calls,...e.map(e=>e.call)].map(e=>[e.session_id,e])),i=[...r.values()].sort((e,t)=>sn(e).localeCompare(sn(t))).map(e=>e.session_id),a=[...this._order,...i.filter(e=>!this._order.includes(e))];this._unfolded&&(this._order=a);let o=a.filter(e=>r.has(e));return T`<section class="box calls az">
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
      ${this._unfolded?q(o,e=>e,e=>this._renderCall(e)):D}
    </section>`}};V([_({attribute:!1})],J.prototype,`calls`,void 0),V([_({attribute:!1})],J.prototype,`today`,void 0),V([_({attribute:!1})],J.prototype,`reload`,void 0),V([v()],J.prototype,`_unfolded`,void 0),V([v()],J.prototype,`_row`,void 0),V([v()],J.prototype,`_done`,void 0),V([v()],J.prototype,`_hours`,void 0),n(`arbeitszeit-open-calls`,J);var ln=1e3,un=1e4,dn=`startet erst wieder automatisch, wenn du den Schreibtisch kurz verlässt`,fn={inaktiv:`Inaktiv`,arbeitet:`Arbeitet`,weg:`Weg`,nachfrage:`Nachfrage`,einsatz:`Einsatz`},pn=class extends G{willUpdate(e){if(!e.has(`current`))return;let t=e.get(`current`),n=this.current,r=t&&t.running?.id!==n.running?.id;this.lock.awaiting?(this.lock.awaiting=this.lock.running=!1,this.lock.until=performance.now()+ln):(r&&(this.lock.until=Math.max(this.lock.until,performance.now()+ln)),(r||t&&t.status!==n.status)&&(this._error=void 0))}_wait(e){Object.assign(this.lock,e,{until:performance.now()+un}),setTimeout(()=>this.requestUpdate(),un),this.requestUpdate()}async _tap(e){if(performance.now()<this.lock.until)return;let t=this.current.token,n={};this._wait({tap:n,running:!0,awaiting:!1}),this._error=void 0;let r;try{await this.hass.callWS({type:`arbeitszeit/start_stop`,action:e,shown:t})}catch(e){r=this.refusal(e)}this.lock.tap===n&&(this._error=r,this._wait({awaiting:!0}),this.reload())}_held(e){e.repeat&&(e.key===`Enter`||e.key===` `)&&e.preventDefault()}_since(e){return`seit ${e.started_today?``:`${F(e.date)}, `}${e.start_time} · ${M(e.worked_h)} h`}_button(e){let t=e?`stop`:`start`;return T`<button
      type="button"
      class=${e?``:`primary`}
      data-action=${t}
      aria-disabled=${!!this.lock.running&&performance.now()<this.lock.until}
      @click=${()=>this._tap(t)}
      @keydown=${this._held}
    >
      ${e?`Stoppen`:`Starten`}
    </button>`}_label(){let{status:e,running:t,away_since:n,paused:r}=this.current;return n&&(e===`weg`||e===`nachfrage`)?`Weg seit ${n}`:r&&e===`inaktiv`&&!t?`${fn.inaktiv} · ${dn}`:fn[e]}_today(){let{counted_h:e,target_h:t,counting:n}=this.current.today_figures;if(!e&&!t)return D;let r=Math.round((t-e)*60),i=n&&r>0?` · noch ${N(r/60)}`:``;return T`<span class="today" data-today
      >Heute ${N(e)}${i}</span
    >`}render(){let{status:e,running:t}=this.current;return T`<div class="status-bar">
      <span class="dot ${e}" aria-hidden="true"></span>
      <span class="what"
        ><strong role="status" data-status tabindex="-1"
          >${this._label()}</strong
        >
        ${t?T`<span class="meta">${this._since(t)}</span>`:D}</span
      >
      ${e===`einsatz`?D:this._button(t)} ${this._today()}
      ${W(this._error)}
    </div>`}};V([_({attribute:!1})],pn.prototype,`current`,void 0),V([_({attribute:!1})],pn.prototype,`reload`,void 0),V([_({attribute:!1})],pn.prototype,`lock`,void 0);var mn=l`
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
`;n(`arbeitszeit-status-bar`,pn);var hn=6e4,gn=l`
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
`,Y=class extends j{constructor(...e){super(...e),this._subscribing=!1,this._started=!1,this._request=0,this._reload=()=>{this._load()}}accepts(e){return!0}failed(){}connectedCallback(){super.connectedCallback(),this._timer=setInterval(this._reload,hn),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),clearInterval(this._timer),this._unsubscribe?.(),this._unsubscribe=void 0}async _subscribe(){let e=this.hass;if(!(!e?.connection||this._unsubscribe||this._subscribing)){this._subscribing=!0;try{let t=await e.connection.subscribeMessage(this._reload,{type:`arbeitszeit/subscribe`});this.isConnected?this._unsubscribe=t:t()}catch{}finally{this._subscribing=!1}}}willUpdate(e){e.has(`hass`)&&this.hass&&(this._subscribe(),this._started||this._load())}async _load(){if(!this.hass)return;if(!this._started)try{await this.hass.loadBackendTranslation(`exceptions`,`arbeitszeit`)}catch{}this._started=!0;let e=++this._request;try{let t=await this.hass.callWS(this.message());if(e!==this._request||!this.accepts(t))return;this._data=t,this._error=void 0}catch(t){if(e!==this._request)return;this.failed(),this._error=pt(t)}}async _act(e){this._actionError=void 0;try{await e()}catch(e){this._actionError=pt(e,(e,t)=>this.hass.localize(e,t));return}await this._load()}};V([_({attribute:!1})],Y.prototype,`hass`,void 0),V([v()],Y.prototype,`_data`,void 0),V([v()],Y.prototype,`_error`,void 0),V([v()],Y.prototype,`_actionError`,void 0);var _n=1440;function vn(e){return{from:Math.min(360,...e.map(e=>Math.floor(e.from/60)*60)),to:_n}}function yn(e,t){return(e-t.from)/(t.to-t.from)*100}function bn(e,t){let n=yn(e.from,t),r=Math.max(yn(e.to,t)-n,.8);return`left:${n.toFixed(2)}%;width:${r.toFixed(2)}%`}function xn(e){let t=e=>String(e).padStart(2,`0`);return`${t(Math.floor(e/60))}:${t(e%60)}`}var Sn={work:`Arbeit`,einsatz:`Einsatz`,absence:`Abwesenheit oder Bürotag`},X=class extends G{constructor(...e){super(...e),this._open=!1,this._entry={},this._asking={},this._conflicted=!1}get dirty(){return Object.keys(this._entry).length>0}async _ask(e,t){this._asking={...this._asking,[e]:t},await this.focusOn(`[data-action=${t?`cancel-`:``}${e}]`)}_set(e){this._entry={...this._entry,...e}}_choose(e){this._kind=e,this._entry={},this._asking={},this._error=void 0,this._question=void 0,this._conflicted=!1}async _submit(e,t,n){await this.send(()=>this.service(e,t))?(this._open=!1,this._leave(),this.emit(`az-done`,n)):this._conflicted||=/^absence_(exists|session_conflict)$/.test(this._errorKey??``)}async _leave(){this._choose(),await this.focusOn(`[data-action=add]`)}_saveSession(e){let t=z(this._entry.start??``),n=z(this._entry.end??``);if(!t||!n)return this._error=Pt;let r=this.day.date,i=it(r,t,n),a=this._entry.note,o={date:r,start:t,end:n,kind:e,...i!==r&&{end_date:i},...a&&{note:a}},s=e===`work`?It(lt(i===r?0:1,t,n)):null,c={kind:e,start:`${r} ${t}:00`,end:`${i} ${n}:00`};return this.guard(s,c,()=>this._submit(`add_session`,o,`Gespeichert`))}_saveAbsence(){let{kind:e=`urlaub`,until:t,note:n,force:r}=this._entry;return this._submit(`add_absence`,{start_date:this.day.date,end_date:t||this.day.date,kind:e,...n&&{note:n},...r&&{force:r}},`Gespeichert`)}_renderSessionFields(){let e=z(this._entry.start??``),t=z(this._entry.end??``),n=lt(e&&t&&t<e?1:0,e??``,t??``);return T`<div class="fields">
        ${Dt(`start`,`Beginn`,this._entry.start??``,e=>this._set({start:e}))}
        ${Dt(`end`,`Ende`,this._entry.end??``,e=>this._set({end:e}))}
        ${U(`note`,`Notiz`,this._entry.note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${e&&t&&t<e?T`<p class="meta">Ende am Folgetag</p>`:D}
      ${Mt(n)}`}_renderRemove(e,t){let n={date:this.day.date},r=(e,t)=>H(e,t,()=>this._ask(e,!0),`danger-text`),i=(e,t={})=>At(e,`Wirklich entfernen`,()=>this._submit(`delete_absence`,{...n,...t},`Entfernt`),()=>this._ask(e,!1)),{remove:a,"remove-range":o}=this._asking;return T`<div class="line">
        <span>${`Eingetragen: ${St[e]??e}`}</span>
        <span class="end">
          ${a?i(`remove`):r(`remove`,`Entfernen`)}
          ${t&&!a&&!o?r(`remove-range`,`Ganzen Zeitraum entfernen`):D}
        </span>
      </div>
      ${t&&o?T`<div class="line" data-remove-range>
              <span
                >${t.days} Tage vom ${P(t.first)} bis
                ${P(t.last)} entfernen?</span
              >
              <span class="end">
                ${i(`remove-range`,{whole_range:!0})}
              </span>
            </div>`:D}`}_renderAbsenceFields(){let{absence:e,absence_range:t}=this.day,n=this._entry.kind??`urlaub`;return T`${e?this._renderRemove(e,t):D}
      <div class="fields">
        ${kt(`kind`,`Art`,St,n,e=>this._set({kind:e}))}
        ${U(`until`,`Bis`,this._entry.until??this.day.date,e=>this._set({until:e}),{type:`date`})}
        ${U(`note`,`Notiz`,this._entry.note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${this._conflicted?Ot(`force`,`Trotzdem eintragen`,this._entry.force??!1,e=>this._set({force:e})):D}`}_renderForm(e){return this.renderForm(()=>e===`absence`?this._saveAbsence():this._saveSession(e),()=>this._leave(),e===`absence`?this._renderAbsenceFields():this._renderSessionFields(),{label:`${Sn[e]} für ${F(this.day.date)}`})}render(){return T`<button
        type="button"
        class="add"
        data-action="add"
        aria-expanded=${this._open}
        @click=${()=>{this._open=!this._open,this._choose()}}
      >
        <span aria-hidden="true">+</span> Für ${F(this.day.date)}
        eintragen
      </button>
      ${this._open?T`<div class="actions">
              ${Object.entries(Sn).map(([e,t])=>T`<button
                    type="button"
                    data-action="add-${e}"
                    aria-pressed=${this._kind===e}
                    @click=${()=>this._choose(e)}
                  >
                    ${t}
                  </button>`)}
            </div>`:D}
      ${this._kind?this._renderForm(this._kind):D}`}};V([_({attribute:!1})],X.prototype,`day`,void 0),V([_({attribute:!1})],X.prototype,`today`,void 0),V([v()],X.prototype,`_open`,void 0),V([v()],X.prototype,`_kind`,void 0),V([v()],X.prototype,`_entry`,void 0),V([v()],X.prototype,`_asking`,void 0),V([v()],X.prototype,`_conflicted`,void 0),n(`arbeitszeit-day-entry`,X);var Cn=e=>e.breaks.some(e=>e.status===`pending`);function wn(e,t){let n=!(e.worked_h+e.einsatz_credit_h)&&(e.date>t||!e.target_h);return e.date!==t&&n?`–`:M(e.worked_h)}function Tn(e){let t=[];e.absence&&t.push(St[e.absence]??e.absence),e.holiday&&t.push(e.holiday);for(let n of e.blocks.filter(t=>t.date!==e.date))t.push(`${Ct[n.kind]} von ${F(n.date)}, ${n.start_time} Uhr`);return e.sessions.some(e=>!e.confirmed)&&t.push(`Einsatz unbestätigt`),e.sessions.some(Cn)&&t.push(`Pause offen`),t}function En(e,t){return T`<span class="track" aria-hidden="true">
    ${[...e.blocks].sort((e,t)=>e.kind===t.kind?0:e.kind===`work`?-1:1).map(e=>T`<span
            class="block ${e.kind} ${e.confirmed?``:`unconfirmed`}"
            data-block=${e.session_id}
            style=${bn(e,t)}
          ></span
          >${e.gaps.map(e=>T`<span
                class="gap"
                data-gap=${e.break_id}
                style=${bn(e,t)}
              ></span>`)}`)}
  </span>`}function Dn(e,t,n,r,i){let a=qe(e.date),o=wn(e,t.today),s=Tn(e),c=a>=5&&!e.blocks.length&&!s.length&&o===`–`;return T`<button
    type="button"
    class="day ${r?`open`:``} ${e.date===t.today?`today`:``} ${c?`compact`:``}"
    data-day=${e.date}
    aria-expanded=${r}
    aria-current=${e.date===t.today?`date`:D}
    @click=${i}
  >
    <span class="name"
      >${Ge(a)} ${Number(e.date.slice(8))}.</span
    >
    ${c?T`<span></span>`:En(e,n)}
    <span class="sr">
      ${e.blocks.map(e=>`${Ct[e.kind]} ${xn(e.from)} bis ${xn(e.to)}, `)}
    </span>
    <span class="figures"
      ><strong>${o}</strong>
      ${e.date===t.today?T`<span class="meta">heute</span>`:D}
      ${e.einsatz_credit_h?T`<span class="meta extra"
              >+ ${N(e.einsatz_credit_h)}
              Einsatz${e.einsatz_estimated_h?` geschätzt`:``}</span
            >`:D}</span
    >
    ${s.length?T`<span class="notes">${s.join(` · `)}</span>`:D}
  </button>`}var On=e=>e.ends_with_alarm&&!e.alarm_unanswered,Z=class extends G{constructor(...e){super(...e),this._draft={},this._confirming=!1,this._clashes=[],this._rebased={}}willUpdate(){this.dirty||this._clashes.length||(this._opened=this.session,this._rebased={})}get dirty(){return Object.keys(this._draft).length>0}_set(e){this._draft={...this._draft,...e}}async _save(){let e=this.session,t=On(e)?{...this._draft,end:void 0,endDay:void 0}:this._draft,n=t.start??e.start_time,r=t.end??e.end_time??``;if(!rt(n)||r!==``&&!rt(r))return this._error=Pt;if(r===``&&!e.running)return this._error=`Bitte ein Ende eingeben.`;let i=st(e,t);if(!Object.keys(i).length)return this._error=`Nichts geändert.`;let a=`start`in i||`end`in i,o=ot(e,t),s=(/* @__PURE__ */ new Date()).toTimeString().slice(0,5),c=a&&e.kind===`work`?It(r===``?lt(L(e.date,this.today)-o.start,n,s):lt(o.end-o.start,n,r)):null,l=!e.confirmed&&`employer_credit_hours`in i,u=a||l?{session_id:e.id,start:i.start,end:i.end,...l&&{confirm:!0}}:null;return this.guard(c,u,()=>this._store(i))}async _store(e){let t=vt(this._opened??this.session,e,this._rebased),n={type:`arbeitszeit/save_session`,session_id:this.session.id,...e,shown:t},r;if(!await this.send(async()=>{r=await this.hass.callWS(n)}))return this.emit(`az-changed`);r?.conflicts?.length?this._clashes=r.conflicts.map(t=>({...t,mine:yt(t.field,e)})):this.emit(`az-done`,`Gespeichert`)}async _resolve(e,t){if(this._rebased[e.field]=e.stored,this._clashes=this._clashes.filter(t=>t!==e),!t){let t={...this._draft};for(let n of gt(e.field))delete t[n];this._draft=t}await this.settle(t,this._clashes[0]?.field,()=>this._save())}_renderClashes(){let e=this._opened??this.session,t=st(this.session,this._draft);return this._clashes.map(n=>{let r=yt(n.field,t);return jt(n.field,xt(e,n),bt(e,n.field,r===void 0?n.mine:r),bt(e,n.field,n.stored),e=>this._resolve(n,e))})}async _ask(e){this._confirming=e,await this.focusOn(`[data-action=${e?`cancel-delete`:`delete`}]`)}async _delete(){this._confirming=!1;let e={session_id:this.session.id};await this.send(()=>this.service(`delete_session`,e))?this.emit(`az-done`,wt):await this.focusOn(`[data-action=delete]`)}async _setBreak(e,t){let n={type:`arbeitszeit/set_break`,break_id:e.id,deduct:t,shown:e.status};if(!await this.send(()=>this.hass.callWS(n)))return this.emit(`az-changed`);this.emit(`az-changed`,`Gespeichert`),await this.focusOn(`[data-pause="${e.id}"] button`)}_renderDay(e){let t=ot(this.session,this._draft)[e],n=e===`end`&&this.session.running?Array.from({length:L(this.session.date,this.today)+1},(e,t)=>t):[],r=[.../* @__PURE__ */ new Set([0,1,t,...n])].sort((e,t)=>e-t),i=t=>this._set(e===`start`?{startDay:t}:{endDay:t});return T`<label class="field"
      >${e===`start`?`Tag des Beginns`:`Tag des Endes`}
      <select
        data-field="${e}-day"
        @change=${e=>i(Number(e.target.value))}
      >
        ${r.map(e=>T`<option value=${e} .selected=${e===t}>
              ${F(I(this.session.date,e))}
            </option>`)}
      </select></label
    >`}_renderTimes(){let e=this.session,t=this._draft,n=ot(e,t),r=n.stored>0||n.before||t.startDay!==void 0||t.endDay!==void 0||e.running&&this.today>e.date;return T`<div class="fields">
        ${Dt(`start`,`Beginn`,t.start??e.start_time,e=>this._set({start:e}))}
        ${r?this._renderDay(`start`):D}
      </div>
      <div class="fields">
        ${On(e)?T`<p class="meta">Endet mit dem Alarm</p>`:T`${Dt(`end`,`Ende`,t.end??e.end_time??``,e=>this._set({end:e}))}
              ${r?this._renderDay(`end`):D}`}
      </div>`}_renderDuration(){let e=this.session,t=this._draft,n=ot(e,t),r=t.end??e.end_time;return On(e)||r===null||!ct(e,t)&&n.end<=n.start?D:Mt(lt(n.end-n.start,t.start??e.start_time,r))}_renderCredit(){let{confirmed:e,credit_date:t}=this.session;return this.crediting&&e&&t&&!ct(this.session,this._draft)?T`<p class="meta">Zählt für ${F(t)}.</p>`:D}_renderEinsatz(){let e=this.session,t=this._draft.credit??(!e.no_credit||!!this._draft.hours?.trim());return T`${e.confirmed?D:T`<div class="line">
              <span class="warn">Unbestätigt: zählt noch nicht.</span>
              <arbeitszeit-confirm-call
                .hass=${this.hass}
                .session=${e.id}
                label="Einsatz bestätigen"
                @az-changed=${async e=>{this.emit(`az-changed`,e.detail),await this.focusOn(`[data-action=save]`)}}
              ></arbeitszeit-confirm-call>
            </div>`}
      ${Ot(`credit`,`Als Arbeitszeit anrechnen`,t,e=>this._set({credit:e}))}
      <div class="fields">
        ${Tt(`hours`,`Stunden laut Arbeitgeber`,this._draft.hours??ut(e.employer_minutes),e=>this._set({hours:e}),{placeholder:`z. B. 1:30`})}
      </div>
      ${t?this._renderCredit():D}`}_renderBreak(e){let t=`Pause ${e.start_time}–${e.end_time}`,n=(n,r,i,a)=>T`<button
        type="button"
        data-action=${n}
        aria-label="${t}: ${a}"
        @click=${()=>this._setBreak(e,i)}
      >
        ${r}
      </button>`,r=e.status===`deducted`?`Abgezogen`:`Zählt als Arbeit`;return T`<div class="line" data-pause=${e.id}>
      ${e.status===`pending`?T`<span>${t} · offen</span>
              ${n(`deduct-break`,`Abziehen`,!0,`abziehen`)}
              ${n(`keep-break`,`War Arbeit`,!1,`war Arbeit`)}`:T`<span>${t}</span>
              ${n(`toggle-break`,`${r} ⇄`,e.status!==`deducted`,`${r}, umschalten`)}`}
    </div>`}render(){let e=this.session,t=this._draft.note??e.note;return this.renderForm(()=>this._save(),()=>this.emit(`az-done`),T`${this._renderTimes()} ${this._renderDuration()}
        <div class="fields">
          ${U(`note`,`Notiz`,t,e=>this._set({note:e}),{cls:`grow`})}
        </div>
        ${e.kind===`einsatz`?this._renderEinsatz():D}
        ${e.breaks.map(e=>this._renderBreak(e))}`,{clashes:this._renderClashes(),end:T`<span class="end">
          ${this._confirming?At(`delete`,`Wirklich löschen`,()=>this._delete(),()=>this._ask(!1)):H(`delete`,`Löschen`,()=>this._ask(!0),`danger-text`)}
        </span>`})}};V([_({attribute:!1})],Z.prototype,`session`,void 0),V([_({attribute:!1})],Z.prototype,`crediting`,void 0),V([_({attribute:!1})],Z.prototype,`today`,void 0),V([v()],Z.prototype,`_draft`,void 0),V([v()],Z.prototype,`_confirming`,void 0),V([v()],Z.prototype,`_clashes`,void 0),n(`arbeitszeit-session-editor`,Z);var kn=l`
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
  .az input[type="checkbox"],
  .az input[type="radio"] {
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
  .booked {
    margin: -4px 12px 8px;
  }
  .entries {
    flex-basis: 100%;
    margin: 4px 0;
    padding-left: 18px;
  }
  .az .short button {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    text-align: left;
  }
  .short {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin: 0 12px 8px;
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
  fieldset {
    border: 0;
    margin: 0 0 8px;
    padding: 0;
  }
  legend {
    font-size: 12px;
    color: var(--secondary-text-color);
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
`,An=e=>e===null?null:Math.round(e*60),jn=e=>e===null?``:M(e),Mn=e=>e===null?`keine Buchung`:M(e/60),Nn=(e,t)=>({week:t.week_start,name:e,recorded:t.recorded_h,booked:t.booked_h,value:jn(t.booked_h),entries:t.entries}),Pn=class extends G{constructor(...e){super(...e),this._fields=[],this._clashes=[],this._typed=!1}get dirty(){return this._typed}willUpdate(e){let t=this._fields[0]?.week,n=t&&t!==this.booking.week_start;if(!e.has(`booking`)||n&&this._typed)return;let{before:r}=this.booking,i=[Nn(`Woche`,this.booking),...r?[Nn(`Vorwoche`,r)]:[]].map(e=>{let t=this._fields.find(t=>t.week===e.week),{recorded:n,entries:r}=e;return t?.typed?{...t,recorded:n,entries:r}:e}),a=this._fields.filter(e=>e.typed&&!i.some(t=>t.week===e.week)).map(e=>({...e,recorded:null,entries:[]}));this._fields=[...i,...a]}_update(e,t){this._fields=this._fields.map(n=>n.week===e?{...n,...t}:n)}async _save(){let e=[];for(let t of this._fields){let n=t.value.trim();if(n===jn(t.booked))continue;let r=n===``?0:B(n);if(r===null||r<0||r>10080)return this._error=`${t.name}: „${n}“ ist keine gültige Stundenangabe (z. B. 28:15 oder 28,25, höchstens 168:00).`;e.push({date:t.week,hours:n,shown:An(t.booked)})}if(!e.length)return this.emit(`az-done`,``);let t={};if(!await this.send(async()=>{t=await this.hass.callWS({type:`arbeitszeit/save_weeks`,weeks:e})}))return this.emit(`az-changed`);t.conflicts?.length?this._clashes=t.conflicts:this.emit(`az-done`,`Gespeichert`)}async _resolve(e,t){let n=e.stored===null?null:e.stored/60;this._update(e.date,t?{booked:n}:{booked:n,value:jn(n)}),this._clashes=this._clashes.filter(t=>t!==e),await this.settle(t,this._clashes[0]?.date,()=>this._save())}_renderClash(e){let t=this._fields.find(t=>t.week===e.date).value.trim(),n=t===``?null:B(t),r=Mn(e.stored);return jt(e.date,T`Die Buchung der Woche ab ${P(e.date)} wurde inzwischen
      auf ${r} geändert.`,Mn(n),r,t=>this._resolve(e,t))}_fill(e){this._typed=!0,this.dispatchEvent(new Event(`input`)),this._update(e.week,{value:M(e.recorded),typed:!0})}_renderField(e){let t=An(e.recorded);return T`<div class="line booking" data-booking=${e.week}>
      <span class="name">${e.name} ab ${P(e.week)}</span>
      <span class="meta"
        >${e.recorded===null?D:`erfasst ${M(e.recorded)}\u00a0h`}${e.booked===null?D:` · gebucht ${M(e.booked)}\u00a0h (leer = entfernen)`}</span
      >
      ${t&&t!==An(e.booked)?H(`take-recorded`,`${M(e.recorded)} übernehmen`,()=>this._fill(e)):D}
      ${Tt(`hours-${e.week}`,`Gebucht`,e.value,t=>{this._typed=!0,this._update(e.week,{value:t,typed:!0})},{aria:`Gebucht in der Woche ab ${P(e.week)}`,placeholder:`z. B. 28:15`})}
      ${Nt(e.entries)}
    </div>`}render(){return this.renderForm(()=>this._save(),()=>this.emit(`az-done`),this._fields.map(e=>this._renderField(e)),{label:`Woche buchen`,clashes:this._clashes.map(e=>this._renderClash(e))})}};V([_({attribute:!1})],Pn.prototype,`booking`,void 0),V([v()],Pn.prototype,`_fields`,void 0),V([v()],Pn.prototype,`_clashes`,void 0),n(`arbeitszeit-week-booking`,Pn);var Fn={this_week:`Diese Woche`,last_week:`Letzte Woche`,this_month:`Dieser Monat`,last_month:`Letzter Monat`,this_year:`Dieses Jahr`,last_year:`Letztes Jahr`,custom:`Eigener Zeitraum`},In=class extends G{constructor(...e){super(...e),this._fields={}}_set(e){this._fields={...this._fields,...e}}_export(){let{period:e=`this_month`,from:t,to:n}=this._fields,r=e===`custom`;return this.send(async()=>{let i=await this.hass.callWS({type:`arbeitszeit/export`,period:e,...r&&t&&{from:t},...r&&n&&{to:n}}),a=document.createElement(`a`);a.href=i.url,a.download=i.name,a.click()})}render(){let{period:e=`this_month`}=this._fields;return T`<div class="menu">
      ${W(this._error)}
      <section>
        <h3>CSV herunterladen</h3>
        <div class="fields">
          ${kt(`export-period`,`Zeitraum`,Fn,e,e=>this._set({period:e}))}
          ${e===`custom`?T`${U(`export-from`,`Von`,this._fields.from??``,e=>this._set({from:e}),{type:`date`})}
                ${U(`export-to`,`Bis`,this._fields.to??``,e=>this._set({to:e}),{type:`date`})}`:D}
        </div>
        <div class="actions">
          ${H(`export`,`Herunterladen`,()=>this._export())}
        </div>
      </section>
    </div>`}};V([v()],In.prototype,`_fields`,void 0),n(`arbeitszeit-week-menu`,In);var Q=class extends Y{constructor(){super(),this._menu=!1,this._message=``,this._where=`day`,this._gone=!1,this._booking=!1,this._allWeeks=!1,this._wantsBooking=!1,this._reveal=!1,this._readLinks=()=>{let e=new URLSearchParams(location.search);if(e.get(`book`)!==`1`)return;this._openBooking(),e.delete(`book`);let t=e.toString();history.replaceState(history.state,``,`${location.pathname}${t?`?${t}`:``}${location.hash}`)},this._typed=()=>{this._message=``,this._target&&(this._target=void 0,this._load())},this._changed=(e,t=`day`)=>{this._message=e.detail,this._where=t,this._load()},this._readLinks()}connectedCallback(){super.connectedCallback(),window.addEventListener(`location-changed`,this._readLinks)}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener(`location-changed`,this._readLinks)}_openBooking(){let e=this._data,t=e&&!R(e.week_start,e.today);t&&this._typing()||(this._booking=!t,this._wantsBooking=this._reveal=!0,(t||this._target)&&this._go(`today`))}_form(e){return this.renderRoot?.querySelector(e)}_typing(){return[...this.renderRoot?.querySelectorAll(`arbeitszeit-session-editor, arbeitszeit-day-entry, arbeitszeit-week-booking`)??[]].some(e=>e.dirty)}message(){let e=`arbeitszeit/week`,t=this._target;if(!t&&this._typing())return{type:e,week_start:this._data.week_start};if(t&&`offset`in t)return{type:e,...t.offset&&{week_offset:t.offset}};let n=t?t.start:this._weekStart;return{type:e,...n&&{week_start:n}}}accepts(e){let t=this._target;return!t&&this._typing()&&e.week_start!==this._data.week_start?(this._load(),!1):(t&&(this._weekStart=`offset`in t&&!t.offset?void 0:e.week_start),t&&`start`in t&&(this._wanted=t.day),this._target=void 0,!0)}failed(){this._target=void 0}willUpdate(e){super.willUpdate(e);let t=this._data,n=e.get(`_data`);if(n&&t&&n.week_start!==t.week_start&&(this._openDay=void 0,this._form(`arbeitszeit-week-booking`)?.dirty||(this._booking=this._wantsBooking&&R(t.week_start,t.today)),this._wantsBooking=!1,this._show()),e.has(`_data`)&&t&&this._openDay===void 0){let e=e=>t.days.some(t=>t.date===e),n=e(this._wanted)?this._wanted:void 0;this._wanted=void 0,this._openDay=n??(e(t.today)?t.today:null),n&&this._focusDay(n)}if(e.has(`_data`)&&t&&this._openSession&&!t.days.find(e=>e.date===this._openDay)?.sessions.some(e=>e.id===this._openSession)){let e=this.renderRoot.querySelector(`arbeitszeit-session-editor`)?.contains(this.renderRoot.activeElement);this._openSession=void 0,this._gone=!0,e&&this.updateComplete.then(()=>this.renderRoot.querySelector(`[data-day="${this._openDay}"]`)?.focus())}}updated(){if(zt(this.renderRoot),!this._reveal)return;let e=this._form(`arbeitszeit-week-booking`);e&&(this._reveal=!1,e.updateComplete.then(()=>{let t=e.querySelector(`input`);t?.scrollIntoView?.({block:`center`}),t?.focus()}))}_next(e){if(e===`today`)return{offset:0};let t=this._target;return t&&`offset`in t?{offset:t.offset+e}:{start:Ze(t?.start??this._data.week_start,e)}}_show(e){this._openSession=e,this._message=``,this._gone=!1}async _go(e){this._target=this._next(e),this._openDay=void 0,this._show(),await this._load()}_atWeek(e){let t=this._data;return!this._target&&(e?t.week_start===e:R(t.week_start,t.today))}_openCurrent(){return this._go(`today`)}_openDate(e){return this._target={start:e,day:e},this._openDay=void 0,this._show(),this._load()}async _openWeek(e,t=!0){e!==this._data.week_start&&(this._target={start:e},this._openDay=void 0,this._show(),await this._load(),await this.updateComplete),t&&this._data.week_start===e&&await this._toggleBooking(!0)}_notice(e){this._message=e,this._where=`top`}_navExtra(){return D}async _focusDay(e){await this.updateComplete,this.renderRoot.querySelector(`[data-day="${e}"]`)?.focus()}_toggleDay(e){this._openDay=this._openDay===e?null:e,this._show()}_toggleSession(e){this._show(this._openSession===e?void 0:e)}async _closeSession(e,t){this._openSession=void 0,this._message=e.detail,this._where=`day`,await this.updateComplete,this._focusRow(t,e.detail!==wt),await this._load(),this._gone=!1,await this.updateComplete,this._focusRow(t,e.detail!==wt)}_focusRow(e,t){let n=t&&this.renderRoot.querySelector(`[data-session="${e}"]`),r=`[data-day="${this._openDay}"]`;(n||this.renderRoot.querySelector(r))?.focus()}_renderNav(e){return T`<nav class="weeknav">
        <button
          type="button"
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${()=>this._go(-1)}
        >
          ‹
        </button>
        <span class="label"
          >${Je(e.week_start,e.week_end,e.today)}</span
        >
        <button
          type="button"
          data-action="next-week"
          aria-label="Nächste Woche"
          @click=${()=>this._go(1)}
        >
          ›
        </button>
        ${R(e.week_start,e.today)?D:H(`this-week`,`Heute`,()=>this._go(`today`))}
        <span class="end tools">
          ${this._navExtra()}
          ${H(`book-week`,`Woche buchen`,()=>this._toggleBooking())}
          <button
            type="button"
            data-action="menu"
            aria-label="CSV"
            aria-expanded=${this._menu}
            @click=${()=>this._menu=!this._menu}
          >
            ⋯
          </button>
        </span>
      </nav>
      ${this._menu?T`<arbeitszeit-week-menu
              .hass=${this.hass}
            ></arbeitszeit-week-menu>`:D}`}async _toggleBooking(e=!this._booking){this._booking=e,this._wantsBooking=!1,await this.updateComplete,this.renderRoot.querySelector(this._booking?`arbeitszeit-week-booking input`:`[data-action=book-week]`)?.focus()}_renderBooking(e){return this._booking?T`<arbeitszeit-week-booking
      .hass=${this.hass}
      .booking=${e.booking}
      @input=${this._typed}
      @change=${this._typed}
      @az-changed=${this._changed}
      @az-done=${e=>{this._toggleBooking(!1),e.detail?this._changed(e,`top`):this._message=``}}
    ></arbeitszeit-week-booking>`:D}_renderBooked({booking:e,week_end:t,today:n}){let r=e.recorded_h;if(!r&&e.booked_h===null)return T`<div data-booked>Nichts zu buchen</div>`;let i,a=e.booked_h??0,o=Math.round(e.open_h*60),s=o>0?`noch ${N(o/60)} zu buchen`:`${N(-o/60)} zu viel`;return i=o?T` · gebucht ${M(a)} ·
        <span class="whole">${s}</span>`:t<n&&e.booked_h!==null?T` · gebucht ${M(a)}
        <span role="img" aria-label="vollständig">✓</span>`:` · alles gebucht`,T`<div data-booked>
      <strong>${M(r)}</strong>&nbsp;h gearbeitet${i}
      ${this._booking?D:Nt(e.entries)}
    </div>`}_renderTotal({week_start:e,today:t,total:n}){if(!R(e,t))return D;let{booked_h:r,worked_h:i,until:a}=n;if(!r&&!i)return D;let o=[...n.open_weeks.map(e=>({monday:e.week_start,words:`noch ${N(e.open_h)}`})),...n.over_weeks.map(e=>({monday:e.week_start,words:`${N(e.over_h)} zu viel`}))],s=this._allWeeks?o:o.slice(0,3);return T`<div class="meta booked" data-total>
        Insgesamt gebucht ${M(r)} von ${N(i)}
        ${a?`(bis ${P(a,t)})`:``}
      </div>
      <div class="short">
        ${s.map(({monday:e,words:n})=>T`<button
              type="button"
              data-open-week=${e}
              @click=${()=>this._openWeek(e)}
            >
              <span
                >${Je(e,I(e,6),t)} ·
                ${n}</span
              >
              <span aria-hidden="true">›</span>
            </button>`)}
        ${s.length<o.length?H(`all-weeks`,`alle anzeigen`,()=>this._allWeeks=!0):D}
      </div>`}_renderTotals(e){let t=Ke(e.totals);return T`<div class="totals">
        ${this._renderBooked(e)}
        ${t?T`<div class="meta" data-einsatz-part>${t}</div>`:D}
      </div>
      ${this._renderTotal(e)}`}_status(e){return T`<div class="status" role="status" data-notice>
      ${e?this._message:``}
    </div>`}_renderAxis(e){let t=[];for(let n=6;n*60<=e.to;n+=6)n*60>=e.from&&t.push(n);return T`<div class="axis" aria-hidden="true">
      <span class="scale">
        ${t.map(t=>{let n=yn(t*60,e),r=n<5?0:n>95?100:50;return T`<span
            style="left:${n.toFixed(2)}%;transform:translateX(-${r}%)"
            >${t>24?t-24:t}</span
          >`})}
      </span>
    </div>`}_creditNote(e){let{credited_h:t,lasted_h:n}=e;return!this._data.crediting||e.kind!==`einsatz`||!e.confirmed?``:e.no_credit?`nicht angerechnet`:t===null?``:e.estimated?`geschätzt ${M(t)} h`:e.credit_date===null?``:n!==null&&Math.round(t*60)<Math.round(n*60)?`angerechnet ${M(t)} von ${M(n)}`:`angerechnet ${M(t)} h`}_renderSession(e){let t=this._openSession===e.id,n=e.end_date?L(e.date,e.end_date):0,r=e.breaks.length,i=Cn(e)?` (offen)`:``,a=[`${Ct[e.kind]}${e.confirmed?``:` (unbestätigt)`}`,this._creditNote(e),r?`${r} ${r===1?`Pause`:`Pausen`}${i}`:``,e.note];return T`<button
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
      ${t?T`<arbeitszeit-session-editor
              data-editor=${e.id}
              .hass=${this.hass}
              .session=${e}
              .crediting=${this._data.crediting}
              .today=${this._data.today}
              @az-changed=${this._changed}
              @az-done=${t=>this._closeSession(t,e.id)}
            ></arbeitszeit-session-editor>`:D}`}_renderDetail(e,t){return T`<div
      class="detail"
      data-detail=${e.date}
      @input=${this._typed}
      @change=${this._typed}
    >
      ${this._status(!t)}
      ${e.carried.map(e=>T`<p class="meta" data-carried>
            ${M(e.hours)} h${e.estimated?` (geschätzt)`:``} vom
            Einsatz am ${F(e.date)}, ${e.start_time} Uhr
          </p>`)}
      ${this._gone?T`<p class="warn" role="alert" data-gone>
              Diese Sitzung wurde inzwischen gelöscht oder verschoben.
            </p>`:D}
      ${q(e.sessions,e=>e.id,e=>this._renderSession(e))}
      <arbeitszeit-day-entry
        .hass=${this.hass}
        .day=${e}
        .today=${this._data.today}
        @az-done=${this._changed}
      ></arbeitszeit-day-entry>
    </div>`}view(e){let t=vn(e.days.flatMap(e=>e.blocks)),n=this._where===`top`||!e.days.some(e=>e.date===this._openDay);return T`<div class="az">
      ${this._renderNav(e)} ${this._renderBooking(e)} ${this._status(n)}
      ${this._renderTotals(e)} ${this._renderAxis(t)}
      ${q(e.days,e=>e.date,r=>T`${Dn(r,e,t,this._openDay===r.date,()=>this._toggleDay(r.date))}
          ${this._openDay===r.date?this._renderDetail(r,n):D}`)}
      <div class="legend">
        <span><span class="key work" aria-hidden="true"></span> Arbeit</span>
        <span
          ><span class="key einsatz" aria-hidden="true"></span> Einsatz</span
        >
      </div>
    </div>`}static{this.styles=[gn,kn]}};V([v()],Q.prototype,`_openDay`,void 0),V([v()],Q.prototype,`_openSession`,void 0),V([v()],Q.prototype,`_menu`,void 0),V([v()],Q.prototype,`_message`,void 0),V([v()],Q.prototype,`_where`,void 0),V([v()],Q.prototype,`_gone`,void 0),V([v()],Q.prototype,`_booking`,void 0),V([v()],Q.prototype,`_allWeeks`,void 0);function Ln(e){let t=e.parentNode??e.host,n=t?Ln(t):[];return e instanceof Element?[e,...n]:n}var Rn=class extends Q{constructor(...e){super(...e),this._screen=`week`,this._scrolled=[],this.narrow=!1,this._barLock={until:0},this._sync=()=>{let e=history.state?.arbeitszeit??`week`;e!==this._screen&&(this._screen=e,e===`overview`&&this._returnToTile(),e===`week`&&this._returnHome())}}connectedCallback(){super.connectedCallback(),window.addEventListener(`popstate`,this._sync),window.addEventListener(`location-changed`,this._sync),history.state?.arbeitszeit===`detail`&&!this._list&&history.replaceState({...history.state,arbeitszeit:`week`},``),this._sync()}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener(`popstate`,this._sync),window.removeEventListener(`location-changed`,this._sync)}_step(e){history.pushState({...history.state,arbeitszeit:e},``),this._screen=e}_toTop(){for(let e of Ln(this))e.scrollTop=0}_openOverview(){let e=this._data;this._home=R(e.week_start,e.today)?void 0:e.week_start,this._step(`overview`),this._toTop(),this._focusHeading()}_focusHeading(){this.updateComplete.then(()=>this.renderRoot.querySelector(`h1`)?.focus({preventScroll:!0}))}async _openTile(e){this._scrolled=Ln(this).map(e=>[e,e.scrollTop]),this._tapped=e.week_start,this._step(`detail`),this._toTop(),await this._visit(e)}async _visit(e){if(this._typing()&&e.week_start!==this._data.week_start)return this._notice(`Erst speichern oder abbrechen.`);let t=!R(e.week_start,this._list.today)&&e.open_h!==0;await this._openWeek(e.week_start,t),this._screen===`detail`&&!this.renderRoot.querySelector(`arbeitszeit-week-booking`)&&this._focusHeading()}async _returnToTile(){await this.updateComplete;let e=this.renderRoot.querySelector(`arbeitszeit-overview`);await e?.updateComplete;for(let[e,t]of this._scrolled)e.scrollTop=t;this._tapped&&e?.focusWeek(this._tapped)}_returnHome(){this._data&&!this._typing()&&(this._atWeek(this._home)||(this._home?this._openDate(this._home):this._openCurrent()))}_navExtra(){return this._screen===`week`?H(`lookback`,`Rückblick`,()=>this._openOverview()):D}_renderSteps(e){if(this._screen!==`detail`)return D;let t=this._list&&Wt(this._list,e.week_start);return T`<div class="az steps">
      ${H(`to-overview`,`Zurück zum Rückblick`,()=>history.back())}
      ${t?H(`next-open`,`Nächste offene: ${Je(t.week_start,I(t.week_start,6),e.today)}`,()=>this._visit(t)):D}
    </div>`}async _answer(e,t){await this._act(()=>this.hass.callWS({type:`arbeitszeit/answer_break`,break_id:e.id,deduct:t})),await this.updateComplete;let n=this.renderRoot;n.querySelector(`[data-break="${e.id}"]`)||(n.querySelector(`.questions button`)??n.querySelector(`[data-status]`))?.focus()}async _reply(e,t){await this._act(()=>this.hass.callWS({type:`arbeitszeit/answer_question`,answer:t,session_id:e.session_id,asked:e.asked})),await this.updateComplete,this.renderRoot.querySelector(`[data-status]`)?.focus()}async _fill(e,t){await this._act(()=>this.hass.callWS({type:`arbeitszeit/answer_gap`,session_id:e.session_id,previous_id:e.previous_id,work:t})),await this.updateComplete,this.renderRoot.querySelector(`[data-status]`)?.focus()}_renderGap(e){return T`<div class="line" data-gap=${e.session_id}>
      <span>${e.from}–${e.to} nicht gezählt. War das Arbeit?</span>
      <span class="actions end">
        ${H(`war-arbeit`,`War Arbeit`,()=>this._fill(e,!0),`primary`)}
        ${H(`war-pause`,`War Pause`,()=>this._fill(e,!1))}
      </span>
    </div>`}_renderQuestion(e){let t=e.kind===`away`;return T`<div class="line" data-question=${e.kind}>
      <span
        >${t?`Weg seit ${e.since}. Arbeitszeit beenden?`:`Arbeitszeit läuft seit ${e.since}. Noch dabei?`}</span
      >
      <span class="actions end">
        ${t?T`${H(`stop-left`,`Als ich gegangen bin (${e.since})`,()=>this._reply(e,`stop_left`),`primary`)}
              ${H(`stop-now`,`Jetzt`,()=>this._reply(e,`stop_now`))}
              ${H(`continue`,`Weiterarbeiten`,()=>this._reply(e,`continue`))}`:T`${H(`continue`,`Weiterarbeiten`,()=>this._reply(e,`continue`),`primary`)}
              ${H(`stop-now`,`Jetzt beenden`,()=>this._reply(e,`stop_now`))}`}
      </span>
    </div>`}async _decide(e,t){await this._act(t),await this.updateComplete;let n=this.renderRoot;n.querySelector(`[data-einsatz-question="${e.session_id}"]`)||(n.querySelector(`[data-einsatz-question] button`)??n.querySelector(`[data-day="${e.date}"]`)??n.querySelector(`[data-action=menu]`))?.focus()}async _askDelete(e,t){this._deleting=t?e:void 0,await this.updateComplete;let n=t?`cancel-delete`:`delete-einsatz`;this.renderRoot.querySelector(`[data-einsatz-question="${e}"] [data-action=${n}]`)?.focus()}async _deleteCall(e){this._deleting=void 0,await this._decide(e,()=>this.hass.callService(`arbeitszeit`,`delete_session`,{session_id:e.session_id},void 0,!1))}_renderEinsatzQuestion(e,t){let n=L(e.date,t.today)>6?` ${P(e.date,t.today)}`:``,r=`${Ge(qe(e.date))}${n} ${e.start_time}–${e.end_time}`;return T`<div class="line" data-einsatz-question=${e.session_id}>
      <span>Einsatz ${r} ist unbestätigt und zählt noch nicht.</span>
      <span class="actions end">
        <arbeitszeit-confirm-call
          .hass=${this.hass}
          .session=${e.session_id}
          label="Bestätigen"
          cls="primary"
          @az-changed=${()=>this._decide(e,async()=>{})}
        ></arbeitszeit-confirm-call>
        ${this._deleting===e.session_id?At(`delete`,`Wirklich löschen`,()=>this._deleteCall(e),()=>this._askDelete(e.session_id,!1)):H(`delete-einsatz`,`Löschen`,()=>this._askDelete(e.session_id,!0),`danger-text`)}
      </span>
    </div>`}_renderQuestions(e){let t=e.einsatz_questions.filter(e=>e.kind===`unconfirmed`),n=e.gaps;return!e.pending_breaks.length&&!e.question&&!n.length&&!t.length?D:T`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${e.question?this._renderQuestion(e.question):D}
      ${n.map(e=>this._renderGap(e))}
      ${t.map(t=>this._renderEinsatzQuestion(t,e))}
      ${e.pending_breaks.map(e=>T`<div class="line" data-break=${e.id}>
            <span
              >Pause ${P(e.date)} ${e.start_time}–${e.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${H(`deduct`,`Ja, abziehen`,()=>this._answer(e,!0),`primary`)}
              ${H(`keep`,`Nein, war Arbeit`,()=>this._answer(e,!1))}
            </span>
          </div>`)}
    </section>`}_renderPlanned({planned:e,today:t}){return e.length?T`<section class="box planned az" data-section="planned">
      <h2>Geplant</h2>
      ${e.map(({kind:e,first:n,last:r,days:i})=>{let a=r===n?``:`–${P(r,t)}`;return T`<button
        type="button"
        data-planned=${n}
        @click=${()=>this._openDate(n)}
      >
        ${St[e]??e} ${P(n,t)}${a} · ${i}
        ${i===1?`Tag`:`Tage`}
      </button>`})}
    </section>`:D}render(){let e=this._data;return T`
      <div class="topbar">
        ${this._screen===`overview`?T`<button
                type="button"
                class="back"
                data-action="close-overview"
                aria-label="Zurück"
                @click=${()=>history.back()}
              >
                ‹
              </button>`:T`<ha-menu-button
                .hass=${this.hass}
                .narrow=${this.narrow}
              ></ha-menu-button>`}
        <h1 tabindex="-1">
          ${this._screen===`overview`?`Rückblick`:`Arbeitszeit`}
        </h1>
      </div>
      <main>
        ${this._screen!==`week`||this._list?T`<arbeitszeit-overview
                class="box"
                ?hidden=${this._screen!==`overview`}
                .hass=${this.hass}
                @az-overview=${e=>this._list=e.detail}
                @az-open=${e=>this._openTile(e.detail)}
              ></arbeitszeit-overview>`:D}
        <div ?hidden=${this._screen===`overview`}>
          ${e?this._renderSteps(e):D}
          ${W(this._actionError||this._error)}
          ${e?T`<section class="box current">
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
                  ${this._renderPlanned(e)}`:this._error?D:T`<p class="meta">Lädt …</p>`}
        </div>
      </main>
    `}static{this.styles=[...Q.styles,mn,l`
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
    `]}};V([v()],Rn.prototype,`_screen`,void 0),V([v()],Rn.prototype,`_list`,void 0),V([_({type:Boolean,reflect:!0})],Rn.prototype,`narrow`,void 0),V([v()],Rn.prototype,`_deleting`,void 0);var zn=`Jan Feb Mär Apr Mai Jun Jul Aug Sep Okt Nov Dez`.split(` `),Bn=e=>(/* @__PURE__ */ new Date(`${e}T00:00:00Z`)).toLocaleDateString(`de-DE`,{day:`numeric`,month:`long`,year:`numeric`,timeZone:`UTC`}),$=(e,t)=>e.reduce((e,n)=>e+t(n),0);function Vn(e,t){let n=/* @__PURE__ */ new Map;for(let r of e)n.set(t(r),[...n.get(t(r))??[],r]);return[...n]}var Hn=class extends Y{constructor(...e){super(...e),this._older=!1}message(){return{type:`arbeitszeit/overview`}}accepts(e){return this._emit(`az-overview`,e),!0}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t}))}focusWeek(e){this.renderRoot.querySelector(`[data-week="${e}"]`)?.focus({preventScroll:!0})}_tile(e,t){let{word:n,spoken:r,style:i}=Gt(e,t),a=I(e.week_start,6),o=[e.week_start,a].map(e=>Number(e.slice(8)));return T`<button
      type="button"
      class="tile ${i}"
      data-week=${e.week_start}
      aria-label="${Je(e.week_start,a,t)}: ${r}"
      @click=${()=>this._emit(`az-open`,e)}
    >
      <span>${o[0]}.–${o[1]}.</span>
      <strong class=${n.length>8?`long`:``}>${n}</strong>
    </button>`}_head(e){let t=Ut(e),n=$(t,e=>Math.max(e.open_h,0)),r=$(t,e=>e.calls);return T`<div class="head">
      <div>
        <h2>
          ${t.length?`${t.length} ${t.length===1?`Woche`:`Wochen`} offen`:`Alles eingetragen`}
        </h2>
        <p class="meta">
          ${n?T`<span>${N(n)} fehlen</span>`:D}
          ${r?T`<span
                  >${r}
                  ${r===1?`Gutschrift fehlt`:`Gutschriften fehlen`}</span
                >`:D}
        </p>
      </div>
      ${t.length?H(`show-open`,`Ansehen`,()=>this._emit(`az-open`,t[0]),`primary`):D}
    </div>`}_months(e){let t=Vn(e.weeks,Kt).reverse(),n=Vn(e.weeks,e=>Kt(e).slice(0,4)),r=new Map(n),i=t[0]?.[0]??``,a=`${Number(i.slice(0,4))-1}${i.slice(4)}`,o=this._older?t:t.filter(([e])=>e>a);return T`${q(Vn(o,([e])=>e.slice(0,4)),([e])=>e,([t,n])=>{let i=r.get(t);return T`<div class="year" data-year=${t}>
            <span>${t}</span>
            <span
              >zu Hause
              <strong
                >${M($(i,e=>e.worked_h))}</strong
              ></span
            >
            <span
              >eingetragen
              <strong
                >${M($(i,e=>e.booked_h??0))}</strong
              ></span
            >
          </div>
          ${q(n,([e])=>e,([t,n])=>T`<div class="month" data-month=${t}>
                <span class="name"
                  >${zn[Number(t.slice(5))-1]}<span class="meta hours"
                    >${Math.round($(n,e=>e.worked_h))} h</span
                  ></span
                >
                <div class="tiles">
                  ${q(n,e=>e.week_start,t=>this._tile(t,e.today))}
                </div>
              </div>`)}`})}
    ${o.length<t.length?H(`older`,`Ältere anzeigen`,()=>this._older=!0):D}`}render(){let e=this._data;return T`<div class="az">
      ${W(this._error)}
      ${e?T`${this._head(e)} ${this._months(e)}
              <p class="meta">
                Aufgezeichnet seit ${Bn(e.start_date)}
              </p>`:this._error?D:T`<p class="meta">Lädt …</p>`}
    </div>`}static{this.styles=[gn,kn,l`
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
    `]}};V([v()],Hn.prototype,`_older`,void 0),n(`arbeitszeit-overview`,Hn),n(`arbeitszeit-panel`,Rn);