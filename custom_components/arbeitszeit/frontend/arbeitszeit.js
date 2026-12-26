var e=globalThis,t=e.ShadowRoot&&(e.ShadyCSS===void 0||e.ShadyCSS.nativeShadow)&&`adoptedStyleSheets`in Document.prototype&&`replace`in CSSStyleSheet.prototype,n=Symbol(),r=/* @__PURE__ */ new WeakMap,i=class{constructor(e,t,r){if(this._$cssResult$=!0,r!==n)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,n=this.t;if(t&&e===void 0){let t=n!==void 0&&n.length===1;t&&(e=r.get(n)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),t&&r.set(n,e))}return e}toString(){return this.cssText}},a=e=>new i(typeof e==`string`?e:e+``,void 0,n),o=(e,...t)=>new i(e.length===1?e[0]:t.reduce((t,n,r)=>t+(e=>{if(!0===e._$cssResult$)return e.cssText;if(typeof e==`number`)return e;throw Error(`Value passed to 'css' function must be a 'css' function result: `+e+`. Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.`)})(n)+e[r+1],e[0]),e,n),s=(n,r)=>{if(t)n.adoptedStyleSheets=r.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let t of r){let r=document.createElement(`style`),i=e.litNonce;i!==void 0&&r.setAttribute(`nonce`,i),r.textContent=t.cssText,n.appendChild(r)}},c=t?e=>e:e=>e instanceof CSSStyleSheet?(e=>{let t=``;for(let n of e.cssRules)t+=n.cssText;return a(t)})(e):e,{is:l,defineProperty:u,getOwnPropertyDescriptor:d,getOwnPropertyNames:f,getOwnPropertySymbols:p,getPrototypeOf:m}=Object,h=globalThis,ee=h.trustedTypes,te=ee?ee.emptyScript:``,ne=h.reactiveElementPolyfillSupport,g=(e,t)=>e,re={toAttribute(e,t){switch(t){case Boolean:e=e?te:null;break;case Object:case Array:e=e==null?e:JSON.stringify(e)}return e},fromAttribute(e,t){let n=e;switch(t){case Boolean:n=e!==null;break;case Number:n=e===null?null:Number(e);break;case Object:case Array:try{n=JSON.parse(e)}catch{n=null}}return n}},ie=(e,t)=>!l(e,t),ae={attribute:!0,type:String,converter:re,reflect:!1,useDefault:!1,hasChanged:ie};Symbol.metadata??=Symbol(`metadata`),h.litPropertyMetadata??=/* @__PURE__ */ new WeakMap;var _=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=ae){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let n=Symbol(),r=this.getPropertyDescriptor(e,n,t);r!==void 0&&u(this.prototype,e,r)}}static getPropertyDescriptor(e,t,n){let{get:r,set:i}=d(this.prototype,e)??{get(){return this[t]},set(e){this[t]=e}};return{get:r,set(t){let a=r?.call(this);i?.call(this,t),this.requestUpdate(e,a,n)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??ae}static _$Ei(){if(this.hasOwnProperty(g(`elementProperties`)))return;let e=m(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(g(`finalized`)))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(g(`properties`))){let e=this.properties,t=[...f(e),...p(e)];for(let n of t)this.createProperty(n,e[n])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[e,n]of t)this.elementProperties.set(e,n)}this._$Eh=/* @__PURE__ */ new Map;for(let[e,t]of this.elementProperties){let n=this._$Eu(e,t);n!==void 0&&this._$Eh.set(n,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let n=new Set(e.flat(1/0).reverse());for(let e of n)t.unshift(c(e))}else e!==void 0&&t.push(c(e));return t}static _$Eu(e,t){let n=t.attribute;return!1===n?void 0:typeof n==`string`?n:typeof e==`string`?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=/* @__PURE__ */ new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=/* @__PURE__ */ new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=/* @__PURE__ */ new Map,t=this.constructor.elementProperties;for(let n of t.keys())this.hasOwnProperty(n)&&(e.set(n,this[n]),delete this[n]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return s(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,n){this._$AK(e,n)}_$ET(e,t){let n=this.constructor.elementProperties.get(e),r=this.constructor._$Eu(e,n);if(r!==void 0&&!0===n.reflect){let i=(n.converter?.toAttribute===void 0?re:n.converter).toAttribute(t,n.type);this._$Em=e,i==null?this.removeAttribute(r):this.setAttribute(r,i),this._$Em=null}}_$AK(e,t){let n=this.constructor,r=n._$Eh.get(e);if(r!==void 0&&this._$Em!==r){let e=n.getPropertyOptions(r),i=typeof e.converter==`function`?{fromAttribute:e.converter}:e.converter?.fromAttribute===void 0?re:e.converter;this._$Em=r;let a=i.fromAttribute(t,e.type);this[r]=a??this._$Ej?.get(r)??a,this._$Em=null}}requestUpdate(e,t,n,r=!1,i){if(e!==void 0){let a=this.constructor;if(!1===r&&(i=this[e]),n??=a.getPropertyOptions(e),!((n.hasChanged??ie)(i,t)||n.useDefault&&n.reflect&&i===this._$Ej?.get(e)&&!this.hasAttribute(a._$Eu(e,n))))return;this.C(e,t,n)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(e,t,{useDefault:n,reflect:r,wrapped:i},a){n&&!(this._$Ej??=/* @__PURE__ */ new Map).has(e)&&(this._$Ej.set(e,a??t??this[e]),!0!==i||a!==void 0)||(this._$AL.has(e)||(this.hasUpdated||n||(t=void 0),this._$AL.set(e,t)),!0===r&&this._$Em!==e&&(this._$Eq??=/* @__PURE__ */ new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[e,t]of this._$Ep)this[e]=t;this._$Ep=void 0}let e=this.constructor.elementProperties;if(e.size>0)for(let[t,n]of e){let{wrapped:e}=n,r=this[t];!0!==e||this._$AL.has(t)||r===void 0||this.C(t,void 0,n,r)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(e=>e.hostUpdate?.()),this.update(t)):this._$EM()}catch(t){throw e=!1,this._$EM(),t}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=/* @__PURE__ */ new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(e){}firstUpdated(e){}};_.elementStyles=[],_.shadowRootOptions={mode:`open`},_[g(`elementProperties`)]=/* @__PURE__ */ new Map,_[g(`finalized`)]=/* @__PURE__ */ new Map,ne?.({ReactiveElement:_}),(h.reactiveElementVersions??=[]).push(`2.1.2`);var oe=globalThis,se=e=>e,ce=oe.trustedTypes,le=ce?ce.createPolicy(`lit-html`,{createHTML:e=>e}):void 0,ue=`$lit$`,v=`lit$${Math.random().toFixed(9).slice(2)}$`,de=`?`+v,fe=`<${de}>`,y=document,b=()=>y.createComment(``),x=e=>e===null||typeof e!=`object`&&typeof e!=`function`,pe=Array.isArray,me=e=>pe(e)||typeof e?.[Symbol.iterator]==`function`,he=`[ 	
\f\r]`,S=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,ge=/-->/g,_e=/>/g,C=RegExp(`>|${he}(?:([^\\s"'>=/]+)(${he}*=${he}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,`g`),ve=/'/g,ye=/"/g,be=/^(?:script|style|textarea|title)$/i,w=(e=>(t,...n)=>({_$litType$:e,strings:t,values:n}))(1),T=Symbol.for(`lit-noChange`),E=Symbol.for(`lit-nothing`),xe=/* @__PURE__ */ new WeakMap,D=y.createTreeWalker(y,129);function Se(e,t){if(!pe(e)||!e.hasOwnProperty(`raw`))throw Error(`invalid template strings array`);return le===void 0?t:le.createHTML(t)}var Ce=(e,t)=>{let n=e.length-1,r=[],i,a=t===2?`<svg>`:t===3?`<math>`:``,o=S;for(let t=0;t<n;t++){let n=e[t],s,c,l=-1,u=0;for(;u<n.length&&(o.lastIndex=u,c=o.exec(n),c!==null);)u=o.lastIndex,o===S?c[1]===`!--`?o=ge:c[1]===void 0?c[2]===void 0?c[3]!==void 0&&(o=C):(be.test(c[2])&&(i=RegExp(`</`+c[2],`g`)),o=C):o=_e:o===C?c[0]===`>`?(o=i??S,l=-1):c[1]===void 0?l=-2:(l=o.lastIndex-c[2].length,s=c[1],o=c[3]===void 0?C:c[3]===`"`?ye:ve):o===ye||o===ve?o=C:o===ge||o===_e?o=S:(o=C,i=void 0);let d=o===C&&e[t+1].startsWith(`/>`)?` `:``;a+=o===S?n+fe:l>=0?(r.push(s),n.slice(0,l)+ue+n.slice(l)+v+d):n+v+(l===-2?t:d)}return[Se(e,a+(e[n]||`<?>`)+(t===2?`</svg>`:t===3?`</math>`:``)),r]},we=class e{constructor({strings:t,_$litType$:n},r){let i;this.parts=[];let a=0,o=0,s=t.length-1,c=this.parts,[l,u]=Ce(t,n);if(this.el=e.createElement(l,r),D.currentNode=this.el.content,n===2||n===3){let e=this.el.content.firstChild;e.replaceWith(...e.childNodes)}for(;(i=D.nextNode())!==null&&c.length<s;){if(i.nodeType===1){if(i.hasAttributes())for(let e of i.getAttributeNames())if(e.endsWith(ue)){let t=u[o++],n=i.getAttribute(e).split(v),r=/([.?@])?(.*)/.exec(t);c.push({type:1,index:a,name:r[2],strings:n,ctor:r[1]===`.`?Ee:r[1]===`?`?De:r[1]===`@`?Oe:A}),i.removeAttribute(e)}else e.startsWith(v)&&(c.push({type:6,index:a}),i.removeAttribute(e));if(be.test(i.tagName)){let e=i.textContent.split(v),t=e.length-1;if(t>0){i.textContent=ce?ce.emptyScript:``;for(let n=0;n<t;n++)i.append(e[n],b()),D.nextNode(),c.push({type:2,index:++a});i.append(e[t],b())}}}else if(i.nodeType===8){if(i.data===de)c.push({type:2,index:a});else{let e=-1;for(;(e=i.data.indexOf(v,e+1))!==-1;)c.push({type:7,index:a}),e+=v.length-1}}a++}}static createElement(e,t){let n=y.createElement(`template`);return n.innerHTML=e,n}};function O(e,t,n=e,r){if(t===T)return t;let i=r===void 0?n._$Cl:n._$Co?.[r],a=x(t)?void 0:t._$litDirective$;return i?.constructor!==a&&(i?._$AO?.(!1),a===void 0?i=void 0:(i=new a(e),i._$AT(e,n,r)),r===void 0?n._$Cl=i:(n._$Co??=[])[r]=i),i!==void 0&&(t=O(e,i._$AS(e,t.values),i,r)),t}var Te=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:n}=this._$AD,r=(e?.creationScope??y).importNode(t,!0);D.currentNode=r;let i=D.nextNode(),a=0,o=0,s=n[0];for(;s!==void 0;){if(a===s.index){let t;s.type===2?t=new k(i,i.nextSibling,this,e):s.type===1?t=new s.ctor(i,s.name,s.strings,this,e):s.type===6&&(t=new ke(i,this,e)),this._$AV.push(t),s=n[++o]}a!==s?.index&&(i=D.nextNode(),a++)}return D.currentNode=y,r}p(e){let t=0;for(let n of this._$AV)n!==void 0&&(n.strings===void 0?n._$AI(e[t]):(n._$AI(e,n,t),t+=n.strings.length-2)),t++}},k=class e{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,n,r){this.type=2,this._$AH=E,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=n,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=O(this,e,t),x(e)?e===E||e==null||e===``?(this._$AH!==E&&this._$AR(),this._$AH=E):e!==this._$AH&&e!==T&&this._(e):e._$litType$===void 0?e.nodeType===void 0?me(e)?this.k(e):this._(e):this.T(e):this.$(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==E&&x(this._$AH)?this._$AA.nextSibling.data=e:this.T(y.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:n}=e,r=typeof n==`number`?this._$AC(e):(n.el===void 0&&(n.el=we.createElement(Se(n.h,n.h[0]),this.options)),n);if(this._$AH?._$AD===r)this._$AH.p(t);else{let e=new Te(r,this),n=e.u(this.options);e.p(t),this.T(n),this._$AH=e}}_$AC(e){let t=xe.get(e.strings);return t===void 0&&xe.set(e.strings,t=new we(e)),t}k(t){pe(this._$AH)||(this._$AH=[],this._$AR());let n=this._$AH,r,i=0;for(let a of t)i===n.length?n.push(r=new e(this.O(b()),this.O(b()),this,this.options)):r=n[i],r._$AI(a),i++;i<n.length&&(this._$AR(r&&r._$AB.nextSibling,i),n.length=i)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let t=se(e).nextSibling;se(e).remove(),e=t}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},A=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,n,r,i){this.type=1,this._$AH=E,this._$AN=void 0,this.element=e,this.name=t,this._$AM=r,this.options=i,n.length>2||n[0]!==``||n[1]!==``?(this._$AH=Array(n.length-1).fill(/* @__PURE__ */ new String),this.strings=n):this._$AH=E}_$AI(e,t=this,n,r){let i=this.strings,a=!1;if(i===void 0)e=O(this,e,t,0),a=!x(e)||e!==this._$AH&&e!==T,a&&(this._$AH=e);else{let r=e,o,s;for(e=i[0],o=0;o<i.length-1;o++)s=O(this,r[n+o],t,o),s===T&&(s=this._$AH[o]),a||=!x(s)||s!==this._$AH[o],s===E?e=E:e!==E&&(e+=(s??``)+i[o+1]),this._$AH[o]=s}a&&!r&&this.j(e)}j(e){e===E?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??``)}},Ee=class extends A{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===E?void 0:e}},De=class extends A{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==E)}},Oe=class extends A{constructor(e,t,n,r,i){super(e,t,n,r,i),this.type=5}_$AI(e,t=this){if((e=O(this,e,t,0)??E)===T)return;let n=this._$AH,r=e===E&&n!==E||e.capture!==n.capture||e.once!==n.once||e.passive!==n.passive,i=e!==E&&(n===E||r);r&&this.element.removeEventListener(this.name,this,n),i&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH==`function`?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},ke=class{constructor(e,t,n){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=n}get _$AU(){return this._$AM._$AU}_$AI(e){O(this,e)}},Ae={M:ue,P:v,A:de,C:1,L:Ce,R:Te,D:me,V:O,I:k,H:A,N:De,U:Oe,B:Ee,F:ke};(0,oe.litHtmlPolyfillSupport)?.(we,k),(oe.litHtmlVersions??=[]).push(`3.3.3`);var je=(e,t,n)=>{let r=n?.renderBefore??t,i=r._$litPart$;if(i===void 0){let e=n?.renderBefore??null;r._$litPart$=i=new k(t.insertBefore(b(),e),e,void 0,n??{})}return i._$AI(e),i},Me=globalThis,j=class extends _{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=je(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return T}};j._$litElement$=!0,j.finalized=!0,Me.litElementHydrateSupport?.({LitElement:j}),(0,Me.litElementPolyfillSupport)?.({LitElement:j}),(Me.litElementVersions??=[]).push(`4.2.2`);var Ne=[`Mo`,`Di`,`Mi`,`Do`,`Fr`,`Sa`,`So`],Pe=[`Montag`,`Dienstag`,`Mittwoch`,`Donnerstag`,`Freitag`,`Samstag`,`Sonntag`],Fe=[`Januar`,`Februar`,`März`,`April`,`Mai`,`Juni`,`Juli`,`August`,`September`,`Oktober`,`November`,`Dezember`],Ie=e=>String(e).padStart(2,`0`);function Le(e){return Math.round(e*60)}function M(e){let t=Math.abs(Le(e)),n=`${Math.floor(t/60)}:${Ie(t%60)}`;return Le(e)<0?`−${n}`:n}var Re=e=>`${M(e)}\u00a0h`;function N(e){let t=Le(e);return t===0?`±0:00`:`${t>0?`+`:``}${M(e)}`}function P(e){return Ne[e]??``}function F(e,t){let[n,r,i]=e.split(`-`);return`${i}.${r}.${t===void 0||n===t.slice(0,4)?``:n}`}function ze(e){let[t,n,r]=e.split(`-`).map(Number),i=new Date(Date.UTC(t,n-1,r)),a=i.getUTCDay()||7;i.setUTCDate(i.getUTCDate()+4-a);let o=Date.UTC(i.getUTCFullYear(),0,1);return Math.ceil(((i.getTime()-o)/864e5+1)/7)}function Be(e,t){return`KW ${ze(e)} · ${F(e)}–${F(t)}${t.slice(0,4)}`}function I(e){let[t,n,r]=e.split(`-`).map(Number);return(new Date(Date.UTC(t,n-1,r)).getUTCDay()+6)%7}function L(e){return Pe[I(e)]}function Ve(e,t,n){let[r,i]=[e,t].map(e=>e.split(`-`).map(Number)),a=e=>Fe[e[1]-1],o=r[1]===i[1]?`${r[2]}.`:`${r[2]}. ${a(r)}`,s=r[1]===i[1]?`–`:` – `,c=t.slice(0,4)===n.slice(0,4)?``:` ${i[0]}`;return`${o}${s}${i[2]}. ${a(i)}${c}`}var He=864e5,Ue=e=>{let[t,n,r]=e.split(`-`).map(Number);return Date.UTC(t,n-1,r)};function R(e,t){return new Date(Ue(e)+t*He).toISOString().slice(0,10)}function z(e,t){return Math.round((Ue(t)-Ue(e))/He)}function We(e,t){return R(e,7*t)}function Ge(e,t){return t>=e&&t<We(e,1)}var Ke=/^(\d{1,2})[:.]?(\d{2})$/,qe=/^\d{1,2}$/;function B(e){let t=e.trim();if(qe.test(t))return Number(t)>23?null:`${t.padStart(2,`0`)}:00`;let[,n,r]=Ke.exec(t)??[];return!r||Number(n)>23||Number(r)>59?null:`${n.padStart(2,`0`)}:${r}`}var Je=/^([+-])?(\d+):(\d{2})$/,Ye=/^([+-])?(?:(\d+)(?:[.,](\d+))?|[.,](\d+))$/;function Xe(e){let t=e.trim().replace(`−`,`-`),n=Je.exec(t);if(n){let e=n[1]===`-`?-1:1;return Number(n[3])>59?null:e*(Number(n[2])*60+Number(n[3]))}let r=Ye.exec(t);if(!r)return null;let[,i,a=`0`,o,s]=r,c=o??s??`0`,l=10n**BigInt(c.length),u=(BigInt(c)*120n+l)/(2n*l),d=Number(BigInt(a)*60n+u);return i===`-`?-d:d}function Ze(e,t,n=1/0){let r=Xe(e);if(r===null||r<0&&!t||r>n*60)return null;let i=M(r/60);return i===e.trim()?null:i}function Qe(e){return B(e)!==null}function $e(e,t,n){return n<t?R(e,1):e}var V=(e,t)=>e===void 0?t:B(e)??e;function H(e,t){let n=e.end_date===null?void 0:z(e.date,e.end_date),r=t.startDay??0,i=t.end!==void 0&&Qe(t.end)&&V(t.end,``)<V(t.start,e.start_time),a=i&&(n===void 0||n===r);return{start:r,end:t.endDay??(a?r+1:n??r),stored:n??0,before:i}}function et(e,t){let n={session_id:e.id},r=H(e,t),i=(t,n)=>`${R(e.date,t)} ${n}:00`;if(t.start!==void 0||t.startDay!==void 0){let a=i(r.start,V(t.start,e.start_time));a!==i(0,e.start_time)&&(n.start=a)}if(t.end!==void 0||t.endDay!==void 0){let a=V(t.end,e.end_time??``),o=i(r.end,a),s=e.end_time===null?``:i(r.stored,e.end_time);a!==``&&o!==s&&(n.end=o)}return t.note!==void 0&&t.note!==e.note&&(n.note=t.note),Object.keys(n).length>1?n:null}function tt(e,t){let n=et(e,t);return n!==null&&(`start`in n||`end`in n)}function nt(e,t,n){let r=B(t),i=B(n);if(r===null||i===null)return null;let a=e=>Number(e.slice(0,2))*60+Number(e.slice(3)),o=e*1440+a(i)-a(r);return o>0?M(o/60):null}function rt(e){return e===null?``:M(e/60)}function it(e){return e.credit_date===null?void 0:e.credit_date!==e.date}function at(e,t){let n={session_id:e.id};t.credit!==void 0&&t.credit===e.no_credit&&(n.no_credit=!t.credit);let r=t.hours?.trim();return r!==void 0&&r!==rt(e.employer_minutes)&&(r===``?n.clear_employer_credit=!0:n.employer_credit_hours=r),e.crosses_cutoff&&!e.too_long&&!tt(e,t)&&t.nextDay!==void 0&&t.nextDay!==it(e)&&(n.credit_next_day=t.nextDay),Object.keys(n).length>1?n:null}var ot=`arbeitszeit`,st=`Validation error: `;function ct(e,t){if(typeof e==`string`&&e)return e;if(e instanceof Error&&e.message)return e.message;if(typeof e==`object`&&e){let n=e;if(t&&n.translation_domain===ot&&typeof n.translation_key==`string`){let e=t(`component.${ot}.exceptions.${n.translation_key}.message`,n.translation_placeholders??{});if(e)return e}if(typeof n.message==`string`&&n.message)return n.message.startsWith(st)?n.message.slice(18):n.message}return`Unbekannter Fehler`}var lt={start:[`start`,`startDay`],end:[`end`,`endDay`],note:[`note`],no_credit:[`credit`],employer_minutes:[`hours`],credit_next_day:[`nextDay`]},ut=e=>lt[e]??[],dt={start:`start`,end:`end`,note:`note`,no_credit:`no_credit`,employer_credit_hours:`employer_minutes`,clear_employer_credit:`employer_minutes`,credit_next_day:`credit_next_day`},ft=(e,t)=>e===null||t===null?``:`${e} ${t}:00`;function pt(e,t){return t===`start`?ft(e.date,e.start_time):t===`end`?ft(e.end_date,e.end_time):t===`note`?e.note:t===`no_credit`?e.no_credit:t===`employer_minutes`?e.employer_minutes:it(e)??null}function mt(e,t,n){let r=new Set(Object.keys(t).map(e=>dt[e]).filter(Boolean));return Object.fromEntries([...r].map(t=>[t,t in n?n[t]:pt(e,t)]))}function ht(e,t){return e===`employer_minutes`?t.clear_employer_credit?null:t.employer_credit_hours:t[e]}var gt={start:`Der Beginn wurde`,end:`Das Ende wurde`,note:`Die Notiz wurde`,no_credit:`Die Anrechnung wurde`,employer_minutes:`Die Stunden laut Arbeitgeber wurden`,credit_next_day:`Der Anrechnungstag wurde`};function _t(e,t,n){if(t===`start`||t===`end`){let t=String(n);if(t===``)return`leer`;let r=t.slice(0,10),i=t.slice(11,16);return r===e.date?i:`${L(r)} ${i}`}return t===`note`?`„${String(n)}“`:t===`no_credit`?n?`nicht anrechnen`:`anrechnen`:t===`employer_minutes`?n===null||n===``?`leer`:typeof n==`number`?M(n/60):String(n):n==null?`offen`:L(R(e.date,+!!n))}var vt=(e,t)=>`${gt[t.field]} inzwischen auf ${_t(e,t.field,t.stored)} geändert.`,U=(e,t,n,r=``)=>w`<button type="button" class=${r} data-action=${e} @click=${n}>
    ${t}
  </button>`;function W(e,t,n,r,{type:i=`text`,mode:a=`text`,placeholder:o=``,cls:s=``,aria:c=``}={}){return w`<label class="field ${s}"
    >${t}
    <input
      type=${i}
      inputmode=${a}
      placeholder=${o}
      autocomplete="off"
      aria-label=${c||E}
      data-field=${e}
      .value=${n}
      @input=${e=>r(e.target.value)}
  /></label>`}function G(e,t,n,r,{negative:i=!1,placeholder:a=``,cls:o=``,max:s=1/0,aria:c=``}={}){let l=Ze(n,i,s);return w`<div class="hours ${o}">
    ${W(e,t,n,r,{placeholder:a,aria:c})}
    ${l===null?E:w`<span class="meta" data-preview>= ${l} h</span>`}
  </div>`}function yt(e){let{value:t,selectionStart:n,selectionEnd:r}=e,i=t.replace(/[,.]/g,`:`);return i===t?t:(e.value=i,e.setSelectionRange(n,r),i)}var K=(e,t,n,r)=>w`<label class="field time"
    >${t}
    <input
      type="text"
      inputmode="numeric"
      placeholder="HH:MM"
      autocomplete="off"
      data-field=${e}
      .value=${n}
      @input=${e=>r(yt(e.target))}
      @blur=${e=>{let t=e.target,n=B(t.value);n!==null&&n!==t.value&&queueMicrotask(()=>{t.isConnected&&(t.value=n,r(n))})}}
  /></label>`,bt=(e,t,n,r)=>w`<label class="check"
    ><input
      type="checkbox"
      data-field=${e}
      .checked=${n}
      @change=${e=>r(e.target.checked)}
    />
    ${t}</label
  >`,q=e=>e?w`<div class="error" data-error role="alert">${e}</div>`:E,xt=`Bitte die Uhrzeit als HH:MM eingeben.`,J=class extends j{static properties={hass:{attribute:!1},_error:{state:!0}};_sending=!1;createRenderRoot(){return this}refusal(e){return ct(e,(e,t)=>this.hass.localize(e,t))}async send(e){if(this._sending)return!1;this._sending=!0,this._error=void 0;try{return await e(),!0}catch(e){return this._error=this.refusal(e),!1}finally{this._sending=!1}}service(e,t){return this.hass.callService(`arbeitszeit`,e,t)}get dirty(){return!1}async focusOn(e){await this.updateComplete,this.querySelector(e)?.focus()}emit(e,t=``){this.dispatchEvent(new CustomEvent(e,{detail:t}))}},St=1e3,Ct=1e4,wt=`startet erst wieder automatisch, wenn du den Schreibtisch kurz verlässt`,Tt={inaktiv:`Inaktiv`,arbeitet:`Arbeitet`,weg:`Weg`,nachfrage:`Nachfrage`,einsatz:`Einsatz`},Et=class extends J{static properties={...J.properties,current:{attribute:!1},reload:{attribute:!1},lock:{attribute:!1}};willUpdate(e){if(!e.has(`current`))return;let t=e.get(`current`),n=this.current,r=t&&t.running?.id!==n.running?.id;this.lock.awaiting?(this.lock.awaiting=this.lock.running=!1,this.lock.until=performance.now()+St):(r&&(this.lock.until=Math.max(this.lock.until,performance.now()+St)),(r||t&&t.status!==n.status)&&(this._error=void 0))}_wait(e){Object.assign(this.lock,e,{until:performance.now()+Ct}),setTimeout(()=>this.requestUpdate(),Ct),this.requestUpdate()}async _tap(e){if(performance.now()<this.lock.until)return;let t=this.current.token,n={};this._wait({tap:n,running:!0,awaiting:!1}),this._error=void 0;let r;try{await this.hass.callWS({type:`arbeitszeit/start_stop`,action:e,shown:t})}catch(e){r=this.refusal(e)}this.lock.tap===n&&(this._error=r,this._wait({awaiting:!0}),this.reload())}_held(e){e.repeat&&(e.key===`Enter`||e.key===` `)&&e.preventDefault()}_since(e){return`seit ${e.started_today?``:`${L(e.date)}, `}${e.start_time} · ${M(e.worked_h)} h`}_button(e){let t=e?`stop`:`start`;return w`<button
      type="button"
      class=${e?``:`primary`}
      data-action=${t}
      aria-disabled=${!!this.lock.running&&performance.now()<this.lock.until}
      @click=${()=>this._tap(t)}
      @keydown=${this._held}
    >
      ${e?`Stoppen`:`Starten`}
    </button>`}_label(){let{status:e,running:t,away_since:n,paused:r}=this.current;return n&&(e===`weg`||e===`nachfrage`)?`Weg seit ${n}`:r&&e===`inaktiv`&&!t?`${Tt.inaktiv} · ${wt}`:Tt[e]}render(){let{status:e,running:t}=this.current;return w`<div class="status-bar">
      <span class="dot ${e}" aria-hidden="true"></span>
      <span class="what"
        ><strong role="status" data-status tabindex="-1"
          >${this._label()}</strong
        >
        ${t?w`<span class="meta">${this._since(t)}</span>`:E}</span
      >
      ${e===`einsatz`?E:this._button(t)}
      ${q(this._error)}
    </div>`}},Dt=o`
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
`;customElements.get(`arbeitszeit-status-bar`)||customElements.define(`arbeitszeit-status-bar`,Et);var Ot={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},kt=e=>(...t)=>({_$litDirective$:e,values:t}),At=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,n){this._$Ct=e,this._$AM=t,this._$Ci=n}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}},{I:jt}=Ae,Mt=e=>e,Nt=()=>document.createComment(``),Y=(e,t,n)=>{let r=e._$AA.parentNode,i=t===void 0?e._$AB:t._$AA;if(n===void 0)n=new jt(r.insertBefore(Nt(),i),r.insertBefore(Nt(),i),e,e.options);else{let t=n._$AB.nextSibling,a=n._$AM,o=a!==e;if(o){let t;n._$AQ?.(e),n._$AM=e,n._$AP!==void 0&&(t=e._$AU)!==a._$AU&&n._$AP(t)}if(t!==i||o){let e=n._$AA;for(;e!==t;){let t=Mt(e).nextSibling;Mt(r).insertBefore(e,i),e=t}}}return n},X=(e,t,n=e)=>(e._$AI(t,n),e),Pt={},Ft=(e,t=Pt)=>e._$AH=t,It=e=>e._$AH,Lt=e=>{e._$AR(),e._$AA.remove()},Rt=(e,t,n)=>{let r=/* @__PURE__ */ new Map;for(let i=t;i<=n;i++)r.set(e[i],i);return r},zt=kt(class extends At{constructor(e){if(super(e),e.type!==Ot.CHILD)throw Error(`repeat() can only be used in text expressions`)}dt(e,t,n){let r;n===void 0?n=t:t!==void 0&&(r=t);let i=[],a=[],o=0;for(let t of e)i[o]=r?r(t,o):o,a[o]=n(t,o),o++;return{values:a,keys:i}}render(e,t,n){return this.dt(e,t,n).values}update(e,[t,n,r]){let i=It(e),{values:a,keys:o}=this.dt(t,n,r);if(!Array.isArray(i))return this.ut=o,a;let s=this.ut??=[],c=[],l,u,d=0,f=i.length-1,p=0,m=a.length-1;for(;d<=f&&p<=m;)if(i[d]===null)d++;else if(i[f]===null)f--;else if(s[d]===o[p])c[p]=X(i[d],a[p]),d++,p++;else if(s[f]===o[m])c[m]=X(i[f],a[m]),f--,m--;else if(s[d]===o[m])c[m]=X(i[d],a[m]),Y(e,c[m+1],i[d]),d++,m--;else if(s[f]===o[p])c[p]=X(i[f],a[p]),Y(e,i[d],i[f]),f--,p++;else if(l===void 0&&(l=Rt(o,p,m),u=Rt(s,d,f)),l.has(s[d])){if(l.has(s[f])){let t=u.get(o[p]),n=t===void 0?null:i[t];if(n===null){let t=Y(e,i[d]);X(t,a[p]),c[p]=t}else c[p]=X(n,a[p]),Y(e,i[d],n),i[t]=null;p++}else Lt(i[f]),f--}else Lt(i[d]),d++;for(;p<=m;){let t=Y(e,c[m+1]);X(t,a[p]),c[p++]=t}for(;d<=f;){let e=i[d++];e!==null&&Lt(e)}return this.ut=o,Ft(e,c),T}}),Bt=`/arbeitszeit`,Vt=e=>!!e.panels?.arbeitszeit&&location.pathname.split(`/`)[1]!==`arbeitszeit`;function Ht(e){e.composedPath().some(e=>e instanceof HTMLButtonElement)||e.ctrlKey||e.metaKey||e.shiftKey||(e.preventDefault(),history.pushState(null,``,Bt),window.dispatchEvent(new CustomEvent(`location-changed`,{detail:{replace:!1}})))}var Ut=6e4,Z=o`
  :host {
    display: block;
    container-type: inline-size;
    color: var(--primary-text-color);
  }
  :host([hidden]) {
    display: none;
  }
  .card {
    background: var(--ha-card-background, var(--card-background-color, #fff));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, none);
    border: var(--ha-card-border-width, 1px) solid
      var(--ha-card-border-color, var(--divider-color));
    padding: 12px 16px 16px;
    box-sizing: border-box;
  }
  .card.linked {
    cursor: pointer;
  }
  a.open {
    display: block;
    color: inherit;
    text-decoration: none;
  }
  .title {
    font-size: 16px;
    font-weight: 500;
    margin: 0 0 8px;
  }
  .meta {
    color: var(--secondary-text-color);
    font-size: 13px;
  }
  .error,
  .unavailable {
    border-radius: 8px;
    padding: 8px 12px;
    margin: 8px 0;
  }
  .error {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  .unavailable {
    background: var(--secondary-background-color);
    color: var(--secondary-text-color);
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
  @container (max-width: 400px) {
    .card {
      padding: 8px 10px 12px;
    }
  }
`,Q=class extends j{static properties={hass:{attribute:!1},_config:{state:!0},_data:{state:!0},_error:{state:!0},_actionError:{state:!0}};_unsubscribe;_subscribing=!1;_timer;_started=!1;_request=0;keepsData=!1;accepts(e){return!0}failed(){}opensPanel=!1;setConfig(e){this._config={...e},this._started=!1,this._load()}getCardSize(){return 3}getGridOptions(){return{columns:12,min_columns:4}}connectedCallback(){super.connectedCallback(),this._timer=setInterval(this._reload,Ut),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),clearInterval(this._timer),this._unsubscribe?.(),this._unsubscribe=void 0}async _subscribe(){let e=this.hass;if(!(!e?.connection||this._unsubscribe||this._subscribing)){this._subscribing=!0;try{let t=await e.connection.subscribeMessage(this._reload,{type:`arbeitszeit/subscribe`});this.isConnected?this._unsubscribe=t:t()}catch{}finally{this._subscribing=!1}}}willUpdate(e){e.has(`hass`)&&this.hass&&(this._subscribe(),this._started||this._load())}async _load(){if(!this.hass||!this._config)return;if(!this._started)try{await this.hass.loadBackendTranslation(`exceptions`,`arbeitszeit`)}catch{}this._started=!0;let e=++this._request;try{let t=await this.hass.callWS(this.message());if(e!==this._request||!this.accepts(t))return;this._data=t,this._error=void 0}catch(t){if(e!==this._request)return;this.failed(),this._error=ct(t)}}_link(e){return Vt(this.hass)?w`<a class="open" href="/arbeitszeit">${e}</a>`:e}_barLock={until:0};_reload=()=>{this._load()};async _act(e){this._actionError=void 0;try{await e()}catch(e){this._actionError=ct(e,(e,t)=>this.hass.localize(e,t));return}await this._load()}_flag(e){return this._config?.[e]!==!1}render(){let e=this._config?.title??this.defaultTitle,t,n=this.keepsData&&this._data!==void 0;t=!this.hass||this._error&&!n?w`<div class="unavailable" data-unavailable>
        ${this._error||`Warte auf Home Assistant …`}
      </div>`:this._data?w`${q(this._actionError||this._error)}${this.body(this._data)}`:w`<p class="meta">Lädt …</p>`;let r=this.opensPanel&&this._data!==void 0&&Vt(this.hass);return w`<div
      class="card ${r?`linked`:``}"
      @click=${r?Ht:E}
    >
      ${e?w`<h2 class="title">${e}</h2>`:E}${t}
    </div>`}static styles=Z},Wt=1440;function Gt(e){return{from:Math.min(360,...e.map(e=>Math.floor(e.from/60)*60)),to:Wt}}function Kt(e,t){return(e-t.from)/(t.to-t.from)*100}function qt(e,t){let n=Kt(e.from,t),r=Math.max(Kt(e.to,t)-n,.8);return`left:${n.toFixed(2)}%;width:${r.toFixed(2)}%`}function Jt(e){let t=e=>String(e).padStart(2,`0`);return`${t(Math.floor(e/60))}:${t(e%60)}`}var Yt=class extends J{static properties={...J.properties,start:{attribute:!1},corrections:{attribute:!1},today:{attribute:!1},_deleting:{state:!0}};async _ask(e){this._deleting=e,await this.focusOn(`[data-correction="${e}"] [data-action=cancel-delete]`)}async _cancel(e){this._deleting=void 0,await this.focusOn(`[data-correction="${e}"] [data-action=delete-correction]`)}async _delete(e){this._deleting=void 0,await this.send(()=>this.service(`delete_adjustment`,{id:e}))&&this.emit(`az-changed`,`Saldo-Korrektur gelöscht`)}_note(e){return e.date<this.start.date?` (zählt nicht: vor dem Start)`:e.date>this.today?` (zählt ab diesem Tag)`:``}_row(e){let t=e.reason?` · ${e.reason}`:``;return w`<div class="line" data-correction=${e.id}>
      <span
        >${F(e.date,this.today)} ${N(e.hours)}
        h${t}${this._note(e)}</span
      >
      <span class="end">
        ${this._deleting===e.id?w`${U(`confirm-delete`,`Wirklich löschen`,()=>this._delete(e.id),`danger`)}
              ${U(`cancel-delete`,`Nein`,()=>this._cancel(e.id))}`:U(`delete-correction`,`Löschen`,()=>this._ask(e.id),`danger-text`)}
      </span>
    </div>`}render(){return w`<div class="menu">
      <p>
        Startsaldo ${N(this.start.hours)} h am
        ${F(this.start.date,this.today)}
      </p>
      ${this.corrections.length?this.corrections.map(e=>this._row(e)):w`<p class="meta">Keine Korrekturen.</p>`}
      ${q(this._error)}
    </div>`}};customElements.get(`arbeitszeit-balance`)||customElements.define(`arbeitszeit-balance`,Yt);var Xt={urlaub:`Urlaub`,krank:`Krank`,gleittag:`Gleittag`,buerotag:`Bürotag`,sonstiges:`Sonstiges`},Zt={work:`Arbeit`,einsatz:`Einsatz`},Qt=`Gelöscht`,$t={work:`Arbeit`,einsatz:`Einsatz`,absence:`Abwesenheit oder Bürotag`,booking:`Gebuchte Stunden`,office:`Bürozeit`},en=class extends J{static properties={...J.properties,day:{attribute:!1},_open:{state:!0},_kind:{state:!0},_entry:{state:!0},_removing:{state:!0},_ranging:{state:!0}};constructor(){super(),this._open=!1,this._entry={},this._removing=!1,this._ranging=!1}get dirty(){return Object.keys(this._entry).length>0}async _ask(e){this._removing=e,await this.focusOn(`[data-action=${e?`cancel-remove`:`remove`}]`)}async _askRange(e){this._ranging=e,await this.focusOn(`[data-action=${e?`cancel-remove-range`:`remove-range`}]`)}_set(e){this._entry={...this._entry,...e}}_choose(e){this._kind=e,this._entry={},this._removing=!1,this._ranging=!1,this._error=void 0}async _submit(e,t,n){await this.send(()=>this.service(e,t))&&(this._open=!1,this._leave(),this.emit(`az-done`,n))}async _leave(){this._choose(),await this.focusOn(`[data-action=add]`)}_saveSession(e){let t=B(this._entry.start??``),n=B(this._entry.end??``);if(!t||!n)return this._error=xt;let r=this.day.date,i=$e(r,t,n),a=this._entry.note;return this._submit(`add_session`,{date:r,start:t,end:n,kind:e,...i!==r&&{end_date:i},...a&&{note:a}},`Gespeichert`)}_saveAbsence(){let{kind:e=`urlaub`,until:t,note:n,force:r}=this._entry;return this._submit(`add_absence`,{start_date:this.day.date,end_date:t||this.day.date,kind:e,...n&&{note:n},...r&&{force:r}},`Gespeichert`)}_saveBooking(){return this._submit(`set_booking`,{date:this.day.date,hours:this._hours(),note:this._entry.note??this.day.booked_note??``},`Gespeichert`)}_saveOffice(){return this._submit(`set_office_hours`,{date:this.day.date,hours:this._officeHours()},`Gespeichert`)}_officeHours(){let e=this.day.office_h;return this._entry.hours??(e===null?``:M(e))}_renderOfficeLine(){if(this.day.absence!==`buerotag`)return E;let e=this.day.office_h;return w`<div class="line" data-office>
      <span
        >${e===null?`Bürotag, zählt nicht: Bürozeit fehlt`:`Bürozeit ${Re(e)}`}</span
      >
      ${U(`office`,e===null?`Bürozeit eintragen`:`Ändern`,()=>{this._open=!0,this._choose(`office`)})}
    </div>`}_renderOfficeFields(){let e=this.day.office_h;return w`${e===null?E:this._renderRemove(`Bürozeit: ${M(e)}`,`delete_office_hours`)}
      <div class="fields">
        ${G(`office`,`Stunden im Büro (netto)`,this._officeHours(),e=>this._set({hours:e}),{placeholder:`7:30`})}
      </div>`}_hours(){let e=this.day.booked_h;return this._entry.hours??(e===null?``:M(e))}_renderSessionFields(){let e=B(this._entry.start??``),t=B(this._entry.end??``),n=nt(e&&t&&t<e?1:0,e??``,t??``);return w`<div class="fields">
        ${K(`start`,`Beginn`,this._entry.start??``,e=>this._set({start:e}))}
        ${K(`end`,`Ende`,this._entry.end??``,e=>this._set({end:e}))}
        ${W(`note`,`Notiz`,this._entry.note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${e&&t&&t<e?w`<p class="meta">Ende am Folgetag</p>`:E}
      ${n===null?E:w`<p class="meta" data-duration>Dauer ${n} h</p>`}`}_renderRemove(e,t,n){let r={date:this.day.date},i={...r,whole_range:!0};return w`<div class="line">
        <span>${e}</span>
        <span class="end">
          ${this._removing?w`${U(`confirm-remove`,`Wirklich entfernen`,()=>this._submit(t,r,`Entfernt`),`danger`)}
        ${U(`cancel-remove`,`Nein`,()=>this._ask(!1))}`:U(`remove`,`Entfernen`,()=>this._ask(!0),`danger-text`)}
          ${n&&!this._removing&&!this._ranging?U(`remove-range`,`Ganzen Zeitraum entfernen`,()=>this._askRange(!0),`danger-text`):E}
        </span>
      </div>
      ${n&&this._ranging?w`<div class="line" data-remove-range>
              <span
                >${n.days} Tage vom ${F(n.first)} bis
                ${F(n.last)} entfernen?</span
              >
              <span class="end">
                ${U(`confirm-remove-range`,`Wirklich entfernen`,()=>this._submit(t,i,`Entfernt`),`danger`)}
                ${U(`cancel-remove-range`,`Nein`,()=>this._askRange(!1))}
              </span>
            </div>`:E}`}_renderAbsenceFields(){let e=this.day.absence;return w`${e?this._renderRemove(`Eingetragen: ${Xt[e]??e}`,`delete_absence`,this.day.absence_range):E}
      <div class="fields">
        <label class="field"
          >Art
          <select
            data-field="kind"
            @change=${e=>this._set({kind:e.target.value})}
          >
            ${Object.entries(Xt).map(([e,t])=>w`<option
                  value=${e}
                  ?selected=${e===(this._entry.kind??`urlaub`)}
                >
                  ${t}
                </option>`)}
          </select></label
        >
        ${W(`until`,`Bis`,this._entry.until??this.day.date,e=>this._set({until:e}),{type:`date`})}
        ${W(`note`,`Notiz`,this._entry.note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${bt(`force`,`Trotzdem eintragen`,this._entry.force??!1,e=>this._set({force:e}))}`}_renderBookingFields(){let e=this.day.booked_h;return w`${e===null?E:this._renderRemove(`Gebucht: ${M(e)}`,`delete_booking`)}
      <div class="fields">
        ${G(`hours`,`Stunden`,this._hours(),e=>this._set({hours:e}),{placeholder:`7:00`,max:24})}
        ${W(`note`,`Notiz`,this._entry.note??this.day.booked_note??``,e=>this._set({note:e}),{cls:`grow`})}
      </div>`}_renderForm(e){let t=()=>e===`absence`?this._saveAbsence():e===`booking`?this._saveBooking():e===`office`?this._saveOffice():this._saveSession(e);return w`<form
      class="editor"
      aria-label="${$t[e]} für ${L(this.day.date)}"
      @submit=${e=>{e.preventDefault(),t()}}
    >
      ${e===`absence`?this._renderAbsenceFields():e===`booking`?this._renderBookingFields():e===`office`?this._renderOfficeFields():this._renderSessionFields()}
      ${q(this._error)}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${U(`cancel`,`Abbrechen`,()=>this._leave())}
      </div>
    </form>`}render(){return w`${this._renderOfficeLine()}<button
        type="button"
        class="add"
        data-action="add"
        aria-expanded=${this._open}
        @click=${()=>{this._open=!this._open,this._choose()}}
      >
        <span aria-hidden="true">+</span> Für ${L(this.day.date)}
        eintragen
      </button>
      ${this._open?w`<div class="actions">
              ${Object.entries($t).filter(([e])=>e!==`office`).map(([e,t])=>w`<button
                      type="button"
                      data-action="add-${e}"
                      aria-pressed=${this._kind===e}
                      @click=${()=>this._choose(e)}
                    >
                      ${t}
                    </button>`)}
            </div>`:E}
      ${this._kind?this._renderForm(this._kind):E}`}};customElements.get(`arbeitszeit-day-entry`)||customElements.define(`arbeitszeit-day-entry`,en);var tn=e=>e.breaks.some(e=>e.status===`pending`);function nn(e,t){let n=e.worked_h+e.einsatz_credit_h;return e.date===t?[M(n),`heute`]:!n&&(e.date>t||!e.target_h)?[`–`,``]:[M(n),rn(e)?``:N(n-e.target_h)]}var rn=e=>e.before_start||e.absence===`buerotag`&&e.office_h===null,an=e=>!e.absence||e.office_h!==null;function on(e){return e.absence===`buerotag`?e.office_h===null?`Bürotag, zählt nicht: Bürozeit fehlt`:`Bürotag · Büro ${M(e.office_h)}`:Xt[e.absence]??e.absence}function sn(e){return an(e)?e.target_h-e.worked_h-e.einsatz_credit_h:0}function cn(e,t,n){let r=[],i=t.crediting;e.absence&&r.push(on(e)),e.holiday&&r.push(e.holiday);for(let t of e.corrections)r.push(`Korrektur ${N(t.hours)}${t.reason?` · ${t.reason}`:``}`);if(e.date===t.today&&Math.round(sn(e)*60)>0&&r.push(`noch ${Re(sn(e))}`),e.booked_h!==null){let t=e.diff_h===null?``:` (${N(e.diff_h)})`;r.push(`Gebucht ${M(e.booked_h)}${t}`)}for(let t of e.blocks.filter(t=>t.date!==e.date))r.push(`${Zt[t.kind]} von ${L(t.date)}, ${t.start_time} Uhr`);return i&&e.sessions.some(e=>e.credit_question)&&r.push(`Anrechnungstag fehlt`),e.sessions.some(e=>!e.confirmed)&&r.push(`Einsatz unbestätigt`),n&&e.sessions.some(tn)&&r.push(`Pause offen`),r}function ln(e,t,n){return w`<span class="track" aria-hidden="true">
    ${[...e.blocks].sort((e,t)=>e.kind===t.kind?0:e.kind===`work`?-1:1).map(e=>w`<span
            class="block ${e.kind} ${e.confirmed?``:`unconfirmed`}"
            data-block=${e.session_id}
            style=${qt(e,t)}
          ></span
          >${(n?e.gaps:[]).map(e=>w`<span
                class="gap"
                data-gap=${e.break_id}
                style=${qt(e,t)}
              ></span>`)}`)}
  </span>`}function un(e,t,n,r,i,a){let o=I(e.date),[s,c]=nn(e,t.today),l=cn(e,t,i),u=o>=5&&!e.blocks.length&&!l.length&&s===`–`;return w`<button
    type="button"
    class="day ${r?`open`:``} ${e.date===t.today?`today`:``} ${u?`compact`:``}"
    data-day=${e.date}
    aria-expanded=${r}
    @click=${a}
  >
    <span class="name"
      >${P(o)} ${Number(e.date.slice(8))}.</span
    >
    ${u?w`<span></span>`:ln(e,n,i)}
    <span class="sr">
      ${e.blocks.map(e=>`${Zt[e.kind]} ${Jt(e.from)} bis ${Jt(e.to)}, `)}
    </span>
    <span class="figures"
      ><strong>${s}</strong> <span class="meta">${c}</span></span
    >
    ${l.length?w`<span class="notes">${l.join(` · `)}</span>`:E}
  </button>`}var dn=e=>e.ends_with_alarm&&!e.alarm_unanswered,fn=class extends J{static properties={...J.properties,session:{attribute:!1},showBreaks:{attribute:!1},crediting:{attribute:!1},today:{attribute:!1},_draft:{state:!0},_confirming:{state:!0},_clashes:{state:!0}};_opened;_rebased={};_keep=!1;constructor(){super(),this._draft={},this._confirming=!1,this._clashes=[]}willUpdate(){this.dirty||this._clashes.length||(this._opened=this.session,this._rebased={})}get dirty(){return Object.keys(this._draft).length>0}_set(e){this._draft={...this._draft,...e}}async _save(){let e=this.session,t=dn(e)?{...this._draft,end:void 0,endDay:void 0}:this._draft,n=t.start??e.start_time,r=t.end??e.end_time??``;if(!Qe(n)||r!==``&&!Qe(r))return this._error=xt;if(r===``&&!e.running)return this._error=`Bitte ein Ende eingeben.`;let i={...et(e,t),...e.kind===`einsatz`&&at(e,t)};if(!(`session_id`in i))return this._error=`Nichts geändert.`;let a=mt(this._opened??e,i,this._rebased),o={type:`arbeitszeit/save_session`,...i,shown:a},s;if(!await this.send(async()=>{s=await this.hass.callWS(o)}))return this.emit(`az-changed`);s?.conflicts?.length?this._clashes=s.conflicts.map(e=>({...e,mine:ht(e.field,i)})):this.emit(`az-done`,`Gespeichert`)}async _resolve(e,t){if(this._rebased[e.field]=e.stored,this._clashes=this._clashes.filter(t=>t!==e),!t){let t={...this._draft};for(let n of ut(e.field))delete t[n];this._draft=t,this.emit(`az-changed`)}if(this._keep||=t,this._clashes.length)return this.focusOn(`[data-conflict=${this._clashes[0].field}]`);if(!this._keep)return this.focusOn(`[data-action=save]`);this._keep=!1,await this._save()}_renderClashes(){let e=this._opened??this.session,t={...et(this.session,this._draft),...e.kind===`einsatz`&&at(this.session,this._draft)};return this._clashes.map(n=>{let r=ht(n.field,t),i=r===void 0?n.mine:r;return w`<div
        class="conflict"
        role="alert"
        tabindex="-1"
        data-conflict=${n.field}
      >
        <p>${vt(e,n)}</p>
        <div class="actions">
          ${U(`keep-mine`,`Meinen Wert speichern (${_t(e,n.field,i)})`,()=>this._resolve(n,!0),`primary`)}
          ${U(`take-stored`,`${_t(e,n.field,n.stored)} übernehmen`,()=>this._resolve(n,!1))}
        </div>
      </div>`})}async _ask(e){this._confirming=e,await this.focusOn(`[data-action=${e?`cancel-delete`:`delete`}]`)}async _delete(){this._confirming=!1;let e={session_id:this.session.id};await this.send(()=>this.service(`delete_session`,e))?this.emit(`az-done`,Qt):await this.focusOn(`[data-action=delete]`)}async _confirmCall(){let e={type:`arbeitszeit/confirm_session`,session_id:this.session.id};await this.send(()=>this.hass.callWS(e))&&(this.emit(`az-changed`,`Bestätigt`),await this.focusOn(`[data-action=save]`))}async _setBreak(e,t){let n={type:`arbeitszeit/set_break`,break_id:e.id,deduct:t,shown:e.status};if(!await this.send(()=>this.hass.callWS(n)))return this.emit(`az-changed`);this.emit(`az-changed`,`Gespeichert`),await this.focusOn(`[data-pause="${e.id}"] button`)}_renderDay(e){let t=H(this.session,this._draft)[e],n=e===`end`&&this.session.running?Array.from({length:z(this.session.date,this.today)+1},(e,t)=>t):[],r=[.../* @__PURE__ */ new Set([0,1,t,...n])].sort((e,t)=>e-t),i=t=>this._set(e===`start`?{startDay:t}:{endDay:t});return w`<label class="field"
      >${e===`start`?`Tag des Beginns`:`Tag des Endes`}
      <select
        data-field="${e}-day"
        @change=${e=>i(Number(e.target.value))}
      >
        ${r.map(e=>w`<option value=${e} .selected=${e===t}>
              ${L(R(this.session.date,e))}
            </option>`)}
      </select></label
    >`}_renderTimes(){let e=this.session,t=this._draft,n=H(e,t),r=n.stored>0||n.before||t.startDay!==void 0||t.endDay!==void 0||e.running&&this.today>e.date;return w`<div class="fields">
        ${K(`start`,`Beginn`,t.start??e.start_time,e=>this._set({start:e}))}
        ${r?this._renderDay(`start`):E}
      </div>
      <div class="fields">
        ${dn(e)?w`<p class="meta">Endet mit dem Alarm</p>`:w`${K(`end`,`Ende`,t.end??e.end_time??``,e=>this._set({end:e}))}
              ${r?this._renderDay(`end`):E}`}
      </div>`}_renderDuration(){let e=this.session,t=this._draft,n=H(e,t),r=t.end??e.end_time;if(dn(e)||r===null||!tt(e,t)&&n.end<=n.start)return E;let i=nt(n.end-n.start,t.start??e.start_time,r);return i===null?E:w`<p class="meta" data-duration>Dauer ${i} h</p>`}_renderCreditDay(){let e=this.session;if(!this.crediting)return E;if(e.too_long)return w`<p class="warn">
        Zu lang für einen Anrechnungstag: Dieser Einsatz wird nicht angerechnet.
      </p>`;let t=tt(e,this._draft);if(!e.crosses_cutoff){if(!e.confirmed||t)return E;let n=(this._draft.hours??rt(e.employer_minutes)).trim()?``:`, höchstens bis zum Soll`;return w`<p class="meta">
        Zählt für ${L(e.credit_date)}${n}.
      </p>`}if(t)return w`<p class="meta">Anrechnungstag nach dem Speichern wählen</p>`;let n=this._draft.nextDay??it(e),r=(t,r)=>w`<label class="check"
        ><input
          type="radio"
          name="credit-${e.id}"
          data-field=${t}
          .checked=${n===r}
          @change=${()=>this._set({nextDay:r})}
        />
        ${L(R(e.date,+!!r))}</label
      >`;return w`<fieldset>
        <legend>Anrechnungstag</legend>
        ${r(`next-day-no`,!1)} ${r(`next-day-yes`,!0)}
      </fieldset>
      ${n===void 0?w`<p class="warn">
              Noch nicht angerechnet: Bitte den Anrechnungstag wählen.
            </p>`:E}`}_renderEinsatz(){let e=this.session,t=this._draft.credit??!e.no_credit;return w`${e.confirmed?E:w`<div class="line">
              <span class="warn">Unbestätigt: zählt noch nicht.</span>
              ${U(`confirm-einsatz`,`Einsatz bestätigen`,()=>this._confirmCall())}
            </div>`}
      ${bt(`credit`,`Als Arbeitszeit anrechnen`,t,e=>this._set({credit:e}))}
      <div class="fields">
        ${G(`hours`,`Stunden laut Arbeitgeber (optional)`,this._draft.hours??rt(e.employer_minutes),e=>this._set({hours:e}),{placeholder:`0:45`})}
      </div>
      ${t?this._renderCreditDay():E}`}_renderBreak(e){let t=`Pause ${e.start_time}–${e.end_time}`,n=(n,r,i,a)=>w`<button
        type="button"
        data-action=${n}
        aria-label="${t}: ${a}"
        @click=${()=>this._setBreak(e,i)}
      >
        ${r}
      </button>`,r=e.status===`deducted`?`Abgezogen`:`Zählt als Arbeit`;return w`<div class="line" data-pause=${e.id}>
      ${e.status===`pending`?w`<span>${t} · offen</span>
              ${n(`deduct-break`,`Abziehen`,!0,`abziehen`)}
              ${n(`keep-break`,`War Arbeit`,!1,`war Arbeit`)}`:w`<span>${t}</span>
              ${n(`toggle-break`,`${r} ⇄`,e.status!==`deducted`,`${r}, umschalten`)}`}
    </div>`}render(){let e=this.session,t=this._draft;return w`<form
      class="editor"
      @submit=${e=>{e.preventDefault(),this._save()}}
    >
      ${this._renderTimes()} ${this._renderDuration()}
      <div class="fields">
        ${W(`note`,`Notiz`,t.note??e.note,e=>this._set({note:e}),{cls:`grow`})}
      </div>
      ${e.kind===`einsatz`?this._renderEinsatz():E}
      ${this.showBreaks?e.breaks.map(e=>this._renderBreak(e)):E}
      ${q(this._error)} ${this._renderClashes()}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${U(`cancel`,`Abbrechen`,()=>this.emit(`az-done`))}
        <span class="end">
          ${this._confirming?w`${U(`confirm-delete`,`Wirklich löschen`,()=>this._delete(),`danger`)}
                ${U(`cancel-delete`,`Nein`,()=>this._ask(!1))}`:U(`delete`,`Löschen`,()=>this._ask(!0),`danger-text`)}
        </span>
      </div>
    </form>`}};customElements.get(`arbeitszeit-session-editor`)||customElements.define(`arbeitszeit-session-editor`,fn);var pn=o`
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
    grid-template-columns: 64px minmax(0, 1fr) 92px;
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
  arbeitszeit-balance,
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
  .menu form {
    margin-top: 16px;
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
    min-width: 72px;
  }
  .booking .meta {
    min-width: 180px;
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
  .az button.link {
    min-height: 44px;
    min-width: 0;
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    text-decoration: underline dotted;
    cursor: pointer;
  }

  @container (max-width: 420px) {
    .axis,
    .az .day {
      grid-template-columns: 48px minmax(0, 1fr) 60px;
      column-gap: 8px;
      padding-left: 8px;
      padding-right: 8px;
    }
    .figures strong,
    .figures .meta {
      display: block;
    }
    .detail {
      padding-left: 8px;
      padding-right: 8px;
    }
    .editor {
      padding: 8px;
    }
  }
`,mn=e=>e.booked===null?null:Math.round(e.booked*60),hn=e=>e.booked===null?``:M(e.booked),gn=e=>{let t=e===``?null:Xe(e);return t===null?e||`keine Buchung`:M(t/60)},_n=e=>e===null?`keine Buchung`:M(e/60),vn=class extends J{static properties={...J.properties,week:{attribute:!1},_fields:{state:!0},_clashes:{state:!0}};_shown={};constructor(){super(),this._fields={},this._clashes=[]}get dirty(){return Object.keys(this._fields).length>0}_known={};_rows(){let e=this._current();for(let t of e)this._known[t.date]=t;let t=Object.keys(this._fields).filter(t=>!e.some(e=>e.date===t)).map(e=>this._known[e]);return[...e,...t].sort((e,t)=>e.date<t.date?-1:1)}_current(){let e=this.week.unbooked_before.map(e=>({date:e.date,recorded:e.recorded_h,booked:null,earlier:!0,buerotag:e.buerotag})),t=this.week.days.filter(e=>e.recorded_h>0||e.booked_h!==null).map(e=>({date:e.date,recorded:e.recorded_h,booked:e.booked_h,earlier:!1,buerotag:e.absence===`buerotag`}));return[...e,...t]}_value(e){return this._fields[e.date]??hn(e)}_set(e,t){e.date in this._shown||(this._shown[e.date]=mn(e)),this._fields={...this._fields,[e.date]:t}}_take(){for(let e of this._rows())e.date<this.week.today&&this._value(e).trim()===``&&this._set(e,M(e.recorded))}_changes(){return this._rows().filter(e=>{let t=this._fields[e.date];return t!==void 0&&t.trim()!==hn(e)})}async _save(){let e=[];for(let t of this._changes()){let n=this._fields[t.date].trim(),r=n===``?0:Xe(n);if(r===null||r<0||r>1440)return this._error=`${L(t.date)}: „${n}“ ist keine gültige Stundenangabe (z. B. 7:30 oder 7,5, höchstens 24:00).`;let i=this._shown[t.date]??mn(t);e.push({date:t.date,hours:n,shown:i})}if(!e.length)return this._error=`Nichts geändert.`;let t={};if(!await this.send(async()=>{t=await this.hass.callWS({type:`arbeitszeit/save_bookings`,bookings:e})}))return this.emit(`az-changed`);t.conflicts?.length?this._clashes=t.conflicts.map(e=>({...e,mine:(this._fields[e.date]??``).trim()})):this.emit(`az-done`,`Gespeichert`)}async _resolve(e,t){if(this._shown[e.date]=e.stored,this._clashes=this._clashes.filter(t=>t!==e),!t){let t={...this._fields};delete t[e.date],this._fields=t,this.emit(`az-changed`)}t&&!this._clashes.length&&await this._save()}_renderClash(e){let t=_n(e.stored);return w`<div class="conflict" role="alert" data-conflict=${e.date}>
      <p>
        Die Buchung für ${L(e.date)} wurde inzwischen auf
        ${t} geändert.
      </p>
      <div class="actions">
        ${U(`keep-mine`,`Meinen Wert speichern (${gn(e.mine)})`,()=>this._resolve(e,!0),`primary`)}
        ${U(`take-stored`,`${t} übernehmen`,()=>this._resolve(e,!1))}
      </div>
    </div>`}_renderRow(e){let t=e.buerotag?`Bürotag, Homeoffice`:`erfasst`;return w`<div class="line booking" data-booking=${e.date}>
      <span class="name"
        >${P(I(e.date))} ${F(e.date)}</span
      >
      <span class="meta"
        >${e.earlier?`Vorwoche · `:``}${t}
        ${M(e.recorded)}&nbsp;h</span
      >
      ${G(`hours-${e.date}`,`Gebucht`,this._value(e),t=>this._set(e,t),{placeholder:`7:00`,aria:`Gebucht für ${L(e.date)}, ${F(e.date)}`})}
    </div>`}render(){return w`<form
      class="editor"
      aria-label="Woche buchen"
      @submit=${e=>{e.preventDefault(),this._save()}}
    >
      ${this._rows().map(e=>this._renderRow(e))}
      <div class="actions">
        ${U(`take-recorded`,`Erfasste Stunden übernehmen`,()=>this._take())}
      </div>
      ${q(this._error)} ${this._clashes.map(e=>this._renderClash(e))}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${U(`cancel`,`Abbrechen`,()=>this.emit(`az-done`))}
      </div>
    </form>`}};customElements.get(`arbeitszeit-week-booking`)||customElements.define(`arbeitszeit-week-booking`,vn);var yn={this_week:`Diese Woche`,last_week:`Letzte Woche`,this_month:`Dieser Monat`,last_month:`Letzter Monat`,this_year:`Dieses Jahr`,last_year:`Letztes Jahr`,custom:`Eigener Zeitraum`},bn=class extends J{static properties={...J.properties,today:{attribute:!1},csv:{attribute:!1},_fields:{state:!0}};constructor(){super(),this._fields={}}willUpdate(e){let[t,n]=(this.csv??``).split(`-`).map(Number);if(!e.has(`csv`)||!n)return;let r=new Date(Date.UTC(t,n,0)).getUTCDate(),i=e=>String(e).padStart(2,`0`),a=`${t}-${i(n)}-01`;this._set({period:`custom`,from:a,to:`${t}-${i(n)}-${i(r)}`})}get dirty(){let{amount:e,reason:t,date:n}=this._fields;return[e,t,n].some(e=>e!==void 0)}_set(e){this._fields={...this._fields,...e}}_export(){let{period:e=`this_month`,from:t,to:n}=this._fields,r=e===`custom`;return this.send(async()=>{let i=await this.hass.callWS({type:`arbeitszeit/export`,period:e,...r&&t&&{from:t},...r&&n&&{to:n}}),a=document.createElement(`a`);a.href=i.url,a.download=i.name,a.click()})}async _adjust(){let{amount:e=``,reason:t=``,date:n=this.today}=this._fields;if(!e.trim()||!t.trim())return this._error=`Bitte Stunden und Grund eingeben.`;if(!n)return this._error=`Bitte ein Datum eingeben.`;let r={hours:e.trim().replace(`−`,`-`),reason:t,date:n};await this.send(()=>this.service(`adjust_balance`,r))&&this.emit(`az-done`,`Saldo korrigiert`)}render(){let{period:e=`this_month`}=this._fields;return w`<div class="menu">
      ${q(this._error)}
      <section
        @input=${e=>e.stopPropagation()}
        @change=${e=>e.stopPropagation()}
      >
        <h3>CSV herunterladen</h3>
        <div class="fields">
          <label class="field"
            >Zeitraum
            <select
              data-field="export-period"
              @change=${e=>this._set({period:e.target.value})}
            >
              ${Object.entries(yn).map(([t,n])=>w`<option value=${t} ?selected=${t===e}>
                    ${n}
                  </option>`)}
            </select></label
          >
          ${e===`custom`?w`${W(`export-from`,`Von`,this._fields.from??``,e=>this._set({from:e}),{type:`date`})}
                ${W(`export-to`,`Bis`,this._fields.to??``,e=>this._set({to:e}),{type:`date`})}`:E}
        </div>
        <div class="actions">
          ${U(`export`,`Herunterladen`,()=>this._export())}
        </div>
      </section>
      <form
        @submit=${e=>{e.preventDefault(),this._adjust()}}
      >
        <h3>Saldo-Korrektur</h3>
        <div class="fields">
          ${G(`amount`,`Stunden (z. B. −1:30)`,this._fields.amount??``,e=>this._set({amount:e}),{negative:!0})}
          ${W(`reason`,`Grund`,this._fields.reason??``,e=>this._set({reason:e}),{cls:`grow`})}
          ${W(`date`,`Datum`,this._fields.date??this.today,e=>this._set({date:e}),{type:`date`})}
        </div>
        <div class="actions">
          <button type="submit" data-action="adjust">Korrigieren</button>
        </div>
      </form>
    </div>`}};customElements.get(`arbeitszeit-week-menu`)||customElements.define(`arbeitszeit-week-menu`,bn);var $=class extends Q{static properties={...Q.properties,_openDay:{state:!0},_openSession:{state:!0},_menu:{state:!0},_message:{state:!0},_where:{state:!0},_balance:{state:!0},_gone:{state:!0},_booking:{state:!0}};_csv;keepsData=!0;_weekStart;_target;constructor(){super(),this._message=``,this._where=`day`,this._balance=!1,this._gone=!1,this._menu=!1,this._booking=!1,this._readLinks()}connectedCallback(){super.connectedCallback(),window.addEventListener(`location-changed`,this._readLinks)}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener(`location-changed`,this._readLinks)}_readLinks=()=>{let e=new URLSearchParams(location.search),t=e.get(`csv`)??``,n=e.get(`book`)===`1`,r=/^\d{4}-(0[1-9]|1[0-2])$/.test(t);if(r&&(this._csv=t,this._menu=!0),n&&(this._booking=!0),!r&&!n)return;e.delete(`csv`),e.delete(`book`);let i=e.toString();history.replaceState(history.state,``,`${location.pathname}${i?`?${i}`:``}${location.hash}`)};_form(e){return this.renderRoot?.querySelector(e)}_typing(){return[...this.renderRoot?.querySelectorAll(`arbeitszeit-session-editor, arbeitszeit-day-entry, arbeitszeit-week-menu, arbeitszeit-week-booking`)??[]].some(e=>e.dirty)}message(){let e=`arbeitszeit/week`,t=this._target;if(!t&&this._typing())return{type:e,week_start:this._data.week_start};if(t&&`offset`in t)return{type:e,...t.offset&&{week_offset:t.offset}};let n=t?t.start:this._weekStart;return{type:e,...n&&{week_start:n}}}accepts(e){let t=this._target;return!t&&this._typing()&&e.week_start!==this._data.week_start?(this._load(),!1):(t&&(this._weekStart=`offset`in t&&!t.offset?void 0:e.week_start),this._target=void 0,!0)}failed(){this._target=void 0}willUpdate(e){super.willUpdate(e);let t=this._data,n=e.get(`_data`);if(n&&t&&n.week_start!==t.week_start&&(this._openDay=void 0,this._form(`arbeitszeit-week-booking`)?.dirty||(this._booking=!1),this._show()),e.has(`_data`)&&t&&this._openDay===void 0&&(this._openDay=t.days.some(e=>e.date===t.today)?t.today:null),e.has(`_data`)&&t&&this._openSession&&!t.days.find(e=>e.date===this._openDay)?.sessions.some(e=>e.id===this._openSession)){let e=this.renderRoot.querySelector(`arbeitszeit-session-editor`)?.contains(this.renderRoot.activeElement);this._openSession=void 0,this._gone=!0,e&&this.updateComplete.then(()=>this.renderRoot.querySelector(`[data-day="${this._openDay}"]`)?.focus())}}_typed=()=>{this._target&&(this._target=void 0,this._load())};_next(e){if(e===`today`)return{offset:0};let t=this._target;return t&&`offset`in t?{offset:t.offset+e}:{start:We(t?.start??this._data.week_start,e)}}_show(e){this._openSession=e,this._message=``,this._gone=!1}async _go(e){this._target=this._next(e),this._openDay=void 0,this._show(),await this._load()}_toggleDay(e){this._openDay=this._openDay===e?null:e,this._show()}_toggleSession(e){this._show(this._openSession===e?void 0:e)}_changed=(e,t=`day`)=>{this._message=e.detail,this._where=t,this._load()};async _closeSession(e,t){this._openSession=void 0,this._message=e.detail,this._where=`day`,await this.updateComplete,this._focusRow(t,e.detail!==Qt),await this._load(),this._gone=!1,await this.updateComplete,this._focusRow(t,e.detail!==Qt)}_focusRow(e,t){let n=t&&this.renderRoot.querySelector(`[data-session="${e}"]`),r=`[data-day="${this._openDay}"]`;(n||this.renderRoot.querySelector(r))?.focus()}_renderNav(e){return w`<nav class="weeknav">
        <button
          type="button"
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${()=>this._go(-1)}
        >
          ‹
        </button>
        <span class="label"
          >${Ve(e.week_start,e.week_end,e.today)}</span
        >
        <button
          type="button"
          data-action="next-week"
          aria-label="Nächste Woche"
          @click=${()=>this._go(1)}
        >
          ›
        </button>
        ${Ge(e.week_start,e.today)?E:U(`this-week`,`Heute`,()=>this._go(`today`))}
        <span class="end tools">
          ${U(`book-week`,`Woche buchen`,()=>this._toggleBooking())}
          <button
            type="button"
            data-action="menu"
            aria-label="CSV und Saldo-Korrektur"
            aria-expanded=${this._menu}
            @click=${()=>this._menu=!this._menu}
          >
            ⋯
          </button>
        </span>
      </nav>
      ${this._menu?w`<arbeitszeit-week-menu
              @input=${this._typed}
              @change=${this._typed}
              .hass=${this.hass}
              .today=${e.today}
              .csv=${this._csv}
              @az-done=${async e=>{this._menu=!1,this._changed(e,`top`),await this.updateComplete,this.renderRoot.querySelector(`[data-action=menu]`)?.focus()}}
            ></arbeitszeit-week-menu>`:E}`}async _toggleBooking(e=!this._booking){this._booking=e,await this.updateComplete,this.renderRoot.querySelector(this._booking?`arbeitszeit-week-booking input`:`[data-action=book-week]`)?.focus()}_renderBooking(e){return this._booking?w`<arbeitszeit-week-booking
      .hass=${this.hass}
      .week=${e}
      @input=${this._typed}
      @change=${this._typed}
      @az-changed=${this._changed}
      @az-done=${e=>{this._toggleBooking(!1),e.detail&&this._changed(e,`top`)}}
    ></arbeitszeit-week-booking>`:E}_renderBalanceButton(e){let t=e.corrections.some(t=>t.date===e.today&&t.date>=e.balance_start.date)?`Saldo bis gestern, mit Korrektur von heute`:`Saldo bis gestern`;return w`<button
      type="button"
      class="link"
      data-action="balance"
      aria-expanded=${this._balance}
      @click=${()=>this._balance=!this._balance}
    >
      ${t} ${N(e.balance_h)}&nbsp;h
    </button>`}_renderTotals(e){let t=Ge(e.week_start,e.today),n=e.week_end<e.today,r=Re(e.totals.target_h);return w`<div class="totals">
        <strong
          >${M(e.totals.worked_h+e.totals.credit_h)}</strong
        >
        <span class="meta"
          >von
          ${r}${t?` diese Woche · `:``}${t?this._renderBalanceButton(e):E}${n&&e.difference_h!==null?` · Differenz ${N(e.difference_h)}\u00a0h`:``}</span
        >
      </div>
      ${t&&this._balance?w`<arbeitszeit-balance
              data-balance
              .hass=${this.hass}
              .start=${e.balance_start}
              .corrections=${e.corrections}
              .today=${e.today}
              @az-changed=${async e=>{this._changed(e,`top`),await this.updateComplete,this.renderRoot.querySelector(`[data-action=balance]`)?.focus()}}
            ></arbeitszeit-balance>`:E}`}_status(e){return w`<div class="status" role="status" data-notice>
      ${e?this._message:``}
    </div>`}_renderAxis(e){let t=[];for(let n=6;n*60<=e.to;n+=6)n*60>=e.from&&t.push(n);return w`<div class="axis" aria-hidden="true">
      <span class="scale">
        ${t.map(t=>{let n=Kt(t*60,e),r=n<5?0:n>95?100:50;return w`<span
            style="left:${n.toFixed(2)}%;transform:translateX(-${r}%)"
            >${t>24?t-24:t}</span
          >`})}
      </span>
    </div>`}_creditNote(e){let{credited_h:t,lasted_h:n}=e,r=t!==null&&n!==null&&Math.round(t*60)<Math.round(n*60),i=e.kind===`einsatz`&&e.confirmed&&!e.no_credit;return this._data.crediting&&i&&e.credit_date!==null&&r?`angerechnet ${M(t)} von ${M(n)}`:``}_renderSession(e){let t=this._openSession===e.id,n=e.end_date?z(e.date,e.end_date):0,r=this._flag(`show_breaks`)?e.breaks.length:0,i=tn(e)?` (offen)`:``,a=[`${Zt[e.kind]}${e.confirmed?``:` (unbestätigt)`}`,this._creditNote(e),r?`${r} ${r===1?`Pause`:`Pausen`}${i}`:``,e.note];return w`<button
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
      ${t?w`<arbeitszeit-session-editor
              data-editor=${e.id}
              .hass=${this.hass}
              .session=${e}
              .showBreaks=${this._flag(`show_breaks`)}
              .crediting=${this._data.crediting}
              .today=${this._data.today}
              @az-changed=${this._changed}
              @az-done=${t=>this._closeSession(t,e.id)}
            ></arbeitszeit-session-editor>`:E}`}_renderDetail(e,t){return w`<div
      class="detail"
      data-detail=${e.date}
      @input=${this._typed}
      @change=${this._typed}
    >
      ${this._status(!t)}
      ${e.carried.map(e=>w`<p class="meta" data-carried>
            ${M(e.hours)} h vom Einsatz am ${L(e.date)},
            ${e.start_time} Uhr
          </p>`)}
      ${this._gone?w`<p class="warn" role="alert" data-gone>
              Diese Sitzung wurde inzwischen gelöscht oder verschoben.
            </p>`:E}
      ${zt(e.sessions,e=>e.id,e=>this._renderSession(e))}
      <arbeitszeit-day-entry
        .hass=${this.hass}
        .day=${e}
        @az-done=${this._changed}
      ></arbeitszeit-day-entry>
    </div>`}view(e){let t=Gt(e.days.flatMap(e=>e.blocks)),n=this._flag(`show_breaks`),r=this._where===`top`||!e.days.some(e=>e.date===this._openDay);return w`<div class="az">
      ${this._renderNav(e)} ${this._renderBooking(e)} ${this._status(r)}
      ${this._renderTotals(e)} ${this._renderAxis(t)}
      ${zt(e.days,e=>e.date,i=>w`${un(i,e,t,this._openDay===i.date,n,()=>this._toggleDay(i.date))}
          ${this._openDay===i.date?this._renderDetail(i,r):E}`)}
      <div class="legend">
        <span><span class="key work" aria-hidden="true"></span> Arbeit</span>
        <span
          ><span class="key einsatz" aria-hidden="true"></span> Einsatz</span
        >
      </div>
    </div>`}static styles=[Z,pn]},xn=class extends ${static properties={...$.properties,narrow:{type:Boolean,reflect:!0},_deleting:{state:!0}};defaultTitle=`Arbeitszeit`;constructor(){super(),this.narrow=!1,this._config={type:`panel`}}body(){throw Error(`the panel renders itself`)}async _answer(e,t){await this._act(()=>this.hass.callWS({type:`arbeitszeit/answer_break`,break_id:e.id,deduct:t})),await this.updateComplete;let n=this.renderRoot;n.querySelector(`[data-break="${e.id}"]`)||(n.querySelector(`.questions button`)??n.querySelector(`[data-status]`))?.focus()}async _reply(e,t){await this._act(()=>this.hass.callWS({type:`arbeitszeit/answer_question`,answer:t,session_id:e.session_id,asked:e.asked})),await this.updateComplete,this.renderRoot.querySelector(`[data-status]`)?.focus()}_renderQuestion(e){let t=e.kind===`away`;return w`<div class="line" data-question=${e.kind}>
      <span
        >${t?`Weg seit ${e.since}. Arbeitszeit beenden?`:`Arbeitszeit läuft seit ${e.since}. Noch dabei?`}</span
      >
      <span class="actions end">
        ${t?w`${U(`stop-left`,`Als ich gegangen bin (${e.since})`,()=>this._reply(e,`stop_left`),`primary`)}
              ${U(`stop-now`,`Jetzt`,()=>this._reply(e,`stop_now`))}
              ${U(`continue`,`Weiterarbeiten`,()=>this._reply(e,`continue`))}`:w`${U(`continue`,`Weiterarbeiten`,()=>this._reply(e,`continue`),`primary`)}
              ${U(`stop-now`,`Jetzt beenden`,()=>this._reply(e,`stop_now`))}`}
      </span>
    </div>`}async _decide(e,t){await this._act(t),await this.updateComplete;let n=this.renderRoot;n.querySelector(`[data-einsatz-question="${e.session_id}"]`)||(n.querySelector(`[data-einsatz-question] button`)??n.querySelector(`[data-day="${e.date}"]`)??n.querySelector(`[data-action=menu]`))?.focus()}_creditCall(e,t){return this._decide(e,()=>this.hass.callService(`arbeitszeit`,`edit_einsatz`,{session_id:e.session_id,...t}))}_confirmCall(e){return this._decide(e,()=>this.hass.callWS({type:`arbeitszeit/confirm_session`,session_id:e.session_id}))}async _askDelete(e,t){this._deleting=t?e:void 0,await this.updateComplete;let n=t?`cancel-delete`:`delete-einsatz`;this.renderRoot.querySelector(`[data-einsatz-question="${e}"] [data-action=${n}]`)?.focus()}async _deleteCall(e){this._deleting=void 0,await this._decide(e,()=>this.hass.callService(`arbeitszeit`,`delete_session`,{session_id:e.session_id}))}_renderEinsatzQuestion(e,t){let n=z(e.date,t.today)>6?` ${F(e.date,t.today)}`:``,r=`${P(I(e.date))}${n} ${e.start_time}–${e.end_time}`;return e.kind===`credit_day`?w`<div class="line" data-einsatz-question=${e.session_id}>
        <span>Einsatz ${r} anrechnen?</span>
        <span class="actions end">
          ${U(`credit-first`,L(e.date),()=>this._creditCall(e,{credit_next_day:!1}))}
          ${U(`credit-next`,L(R(e.date,1)),()=>this._creditCall(e,{credit_next_day:!0}))}
          ${U(`credit-none`,`Nicht anrechnen`,()=>this._creditCall(e,{no_credit:!0}))}
        </span>
      </div>`:w`<div class="line" data-einsatz-question=${e.session_id}>
      <span>Einsatz ${r} ist unbestätigt und zählt noch nicht.</span>
      <span class="actions end">
        ${U(`confirm-einsatz`,`Bestätigen`,()=>this._confirmCall(e),`primary`)}
        ${this._deleting===e.session_id?w`${U(`confirm-delete`,`Wirklich löschen`,()=>this._deleteCall(e),`danger`)}
              ${U(`cancel-delete`,`Nein`,()=>this._askDelete(e.session_id,!1))}`:U(`delete-einsatz`,`Löschen`,()=>this._askDelete(e.session_id,!0),`danger-text`)}
      </span>
    </div>`}_renderQuestions(e){return!e.pending_breaks.length&&!e.question&&!e.einsatz_questions.length?E:w`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${e.question?this._renderQuestion(e.question):E}
      ${e.einsatz_questions.map(t=>this._renderEinsatzQuestion(t,e))}
      ${e.pending_breaks.map(e=>w`<div class="line" data-break=${e.id}>
            <span
              >Pause ${F(e.date)} ${e.start_time}–${e.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${U(`deduct`,`Ja, abziehen`,()=>this._answer(e,!0),`primary`)}
              ${U(`keep`,`Nein, war Arbeit`,()=>this._answer(e,!1))}
            </span>
          </div>`)}
    </section>`}render(){let e=this._data;return w`
      <div class="topbar">
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button>
        <h1>Arbeitszeit</h1>
      </div>
      <main>
        ${q(this._actionError||this._error)}
        ${e?w`<section class="box current">
                  <arbeitszeit-status-bar
                    .hass=${this.hass}
                    .current=${e}
                    .reload=${this._reload}
                    .lock=${this._barLock}
                  ></arbeitszeit-status-bar>
                </section>
                ${this._renderQuestions(e)}
                <section class="box">${this.view(e)}</section>`:this._error?E:w`<p class="meta">Lädt …</p>`}
      </main>
    `}static styles=[...$.styles,Dt,o`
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
      .current,
      .questions {
        padding: 12px;
      }
    `]},Sn={arbeit:`Arbeit`,pc_aktiv:`PC aktiv`,unbekannt:`Unbekannt`,keine_arbeit:`Keine Arbeit`},Cn={at_desk:`Am Schreibtisch`,laptop_online:`Laptop online`,laptop_in_use:`Laptop in Benutzung`,pc_active:`PC aktiv`,start_ok:`Start erlaubt`};function wn(e){return e===!0?`Ja`:e===!1?`Nein`:`Unbekannt`}var Tn=class extends Q{defaultTitle=`Erkennung`;message(){return{type:`arbeitszeit/detection`}}body(e){return w`
      <div class="verdict" data-verdict>
        ${Sn[e.verdict]??e.verdict}
      </div>
      ${e.reasons.length?w`<ul class="reasons">
              ${e.reasons.map(e=>w`<li>${e}</li>`)}
            </ul>`:E}
      ${this._flag(`show_signals`)?w`<div class="signals">
                ${Object.entries(Cn).map(([t,n])=>w`<div data-signal=${t}>
                      <span class="meta">${n}</span>
                      <strong
                        >${t===`start_ok`&&e.paused?`Pausiert`:wn(e.signals[t])}</strong
                      >
                    </div>`)}
              </div>
              ${e.power_w===null?E:w`<p class="meta">
                      Leistung ${e.power_w}
                      W${e.baseline_w===null?E:w` (Grundlast ${e.baseline_w} W)`}
                    </p>`}`:E}
    `}static styles=[Z,o`
      .verdict {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        font-size: 22px;
        font-weight: 500;
      }
      .reasons {
        margin: 8px 0;
        padding-left: 20px;
      }
      .signals {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
        gap: 8px;
        margin-top: 8px;
      }
      .signals div {
        display: flex;
        flex-direction: column;
      }
    `]},En=class extends j{static properties={_config:{state:!0}};switches={};setConfig(e){this._config={...e}}_emit(e){this._config=e,this.dispatchEvent(new CustomEvent(`config-changed`,{detail:{config:e},bubbles:!0,composed:!0}))}_title(e){let t={...this._config};e===``?delete t.title:t.title=e,this._emit(t)}_switch(e,t){this._emit({...this._config,[e]:t})}render(){let e=this._config;return e?w`<div class="editor">
      <label class="row"
        >Titel
        <input
          type="text"
          data-field="title"
          .value=${typeof e.title==`string`?e.title:``}
          @input=${e=>this._title(e.target.value)}
      /></label>
      ${Object.entries(this.switches).map(([t,n])=>w`<label class="row check"
            ><input
              type="checkbox"
              data-field=${t}
              .checked=${e[t]!==!1}
              @change=${e=>this._switch(t,e.target.checked)}
            />
            ${n}</label
          >`)}
    </div>`:w``}static styles=o`
    .editor {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .row {
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 14px;
    }
    .row.check {
      flex-direction: row;
      align-items: center;
      gap: 8px;
    }
    input[type="text"] {
      font: inherit;
      padding: 8px;
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
  `};function Dn(e){return class extends En{switches=e}}var On=class extends ${defaultTitle=`Sitzungen`;body(e){return this.view(e)}static styles=[...$.styles,o`
      .card {
        padding: 12px 0 0;
      }
      .title,
      .card > .error,
      .card > .unavailable,
      .card > .meta {
        margin-left: 12px;
        margin-right: 12px;
      }
    `]},kn=class extends Q{defaultTitle=`Arbeitszeit`;opensPanel=!0;keepsData=!0;message(){return{type:`arbeitszeit/summary`}}_period(e,t,n){return w`<div class="tile" data-tile=${e}>
      <small>${t}</small>
      <strong>${M(n.worked_h+n.credit_h)}</strong>
      <span class="meta"
        >Soll ${M(n.target_h)} · ${N(n.delta_h)}</span
      >
    </div>`}_openLink(){return Vt(this.hass)?this._link(w`<span class="meta">Arbeitszeit öffnen</span>`):E}body(e){let t=w`
      <div class="tiles">
        ${this._flag(`show_today`)?this._period(`today`,`Heute`,e.today):E}
        ${this._flag(`show_week`)?this._period(`week`,`Woche`,e.week):E}
        ${this._flag(`show_balance`)?w`<div class="tile" data-tile="balance">
                <small>Saldo</small>
                <strong>${N(e.balance_h)}</strong>
                <span class="meta"
                  >inkl. heute ${N(e.balance_incl_today_h)}</span
                >
              </div>`:E}
      </div>
    `;return w`<arbeitszeit-status-bar
        .hass=${this.hass}
        .current=${e}
        .reload=${this._reload}
        .lock=${this._barLock}
      ></arbeitszeit-status-bar>
      ${this._flag(`show_today`)||this._flag(`show_week`)||this._flag(`show_balance`)?this._link(t):this._openLink()}`}static styles=[Z,Dt,o`
      arbeitszeit-status-bar {
        display: block;
        margin-bottom: 12px;
      }
      .tiles {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
        gap: 8px;
      }
      .tile {
        display: flex;
        flex-direction: column;
        gap: 2px;
      }
      .tile small {
        color: var(--secondary-text-color);
      }
      .tile strong {
        font-size: 24px;
        font-weight: 500;
      }
      @container (max-width: 400px) {
        .tile strong {
          font-size: 20px;
        }
      }
    `]},An=class extends Q{defaultTitle=`Woche`;opensPanel=!0;message(){return{type:`arbeitszeit/week`}}_bar(e,t){let n=e=>`${Math.round(e/t*100)}%`,r=this._flag(`show_einsatz`);return w`<div class="bar">
      <div class="target" data-target style="bottom:${n(e.target_h)}"></div>
      <div class="stack">
        ${r&&e.einsatz_credit_h>0?w`<div
                class="einsatz"
                data-einsatz
                style="height:${n(e.einsatz_credit_h)}"
              ></div>`:E}
        <div
          class="worked"
          data-worked
          style="height:${n(e.worked_h)}"
        ></div>
      </div>
    </div>`}body(e){let t=this._flag(`show_einsatz`),n=e=>e.worked_h+(t?e.einsatz_credit_h:0),r=Math.max(1,...e.days.map(e=>Math.max(e.target_h,n(e))));return this._link(w`
      <div class="head">
        <span>${Be(e.week_start,e.week_end)}</span>
        <span class="meta"
          >Ist
          ${M(e.totals.worked_h+(t?e.totals.credit_h:0))}
          · Soll ${M(e.totals.target_h)}</span
        >
      </div>
      <div class="days">
        ${e.days.map(i=>w`<div
              class="day ${i.date===e.today?`today`:``}"
              data-day=${i.date}
            >
              ${this._bar(i,r)}
              <strong>${M(n(i))}</strong>
              ${t&&i.einsatz_credit_h>0?w`<small class="einsatz-text"
                      >+${M(i.einsatz_credit_h)} Einsatz</small
                    >`:E}
              <small
                >${P(I(i.date))}
                ${F(i.date)}</small
              >
            </div>`)}
      </div>
    `)}static styles=[Z,o`
      .head {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 4px;
        margin-bottom: 8px;
      }
      .days {
        display: grid;
        grid-template-columns: repeat(7, minmax(0, 1fr));
        gap: 6px;
      }
      .day {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 2px;
        text-align: center;
        font-size: 13px;
        border-radius: 8px;
      }
      .day.today {
        outline: 2px solid var(--primary-color);
      }
      .bar {
        position: relative;
        width: 100%;
        height: 100px;
        border-radius: 6px;
        background: var(--divider-color);
        overflow: hidden;
      }
      .stack {
        position: absolute;
        inset: 0;
        display: flex;
        flex-direction: column-reverse;
      }
      .worked {
        background: var(--primary-color);
      }
      .einsatz {
        background: var(--warning-color, #ff9800);
      }
      .target {
        position: absolute;
        left: 0;
        right: 0;
        border-top: 2px dashed var(--primary-text-color);
        z-index: 1;
      }
      small {
        color: var(--secondary-text-color);
        font-size: 11px;
      }
      @container (max-width: 400px) {
        .bar {
          height: 80px;
        }
        .einsatz-text {
          display: none;
        }
      }
    `]},jn=[{tag:`arbeitszeit-summary`,card:kn,name:`Arbeitszeit: Übersicht`,description:`Heute, Woche und Saldo auf einen Blick.`,switches:{show_today:`Heute anzeigen`,show_week:`Woche anzeigen`,show_balance:`Saldo anzeigen`}},{tag:`arbeitszeit-week`,card:An,name:`Arbeitszeit: Woche`,description:`Balken je Tag mit Soll-Linie und Einsatz-Anrechnung.`,switches:{show_einsatz:`Einsatz-Anrechnung anzeigen`}},{tag:`arbeitszeit-sessions`,card:On,name:`Arbeitszeit: Sitzungen`,description:`Sitzungen der Woche, bearbeiten und löschen.`,switches:{show_breaks:`Pausen anzeigen`}},{tag:`arbeitszeit-detection`,card:Tn,name:`Arbeitszeit: Erkennung`,description:`Urteil, Gründe und Signale der Erkennung (aktualisiert sich alle 60 s).`,switches:{show_signals:`Signale anzeigen`}}],Mn=window.customCards??=[];for(let e of jn){let t=`${e.tag}-editor`;customElements.get(t)||customElements.define(t,Dn(e.switches)),customElements.get(e.tag)||(customElements.define(e.tag,class extends e.card{static getConfigElement(){return document.createElement(t)}static getStubConfig(){return{type:`custom:${e.tag}`}}}),Mn.push({type:e.tag,name:e.name,description:e.description,preview:!1}))}customElements.get(`arbeitszeit-panel`)||customElements.define(`arbeitszeit-panel`,xn);