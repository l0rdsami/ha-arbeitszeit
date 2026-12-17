// node_modules/@lit/reactive-element/css-tag.js
var e = globalThis, t = e.ShadowRoot && (e.ShadyCSS === void 0 || e.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, n = Symbol(), r = /* @__PURE__ */ new WeakMap(), i = class {
	constructor(e, t, r) {
		if (this._$cssResult$ = !0, r !== n) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
		this.cssText = e, this.t = t;
	}
	get styleSheet() {
		let e = this.o, n = this.t;
		if (t && e === void 0) {
			let t = n !== void 0 && n.length === 1;
			t && (e = r.get(n)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), t && r.set(n, e));
		}
		return e;
	}
	toString() {
		return this.cssText;
	}
}, a = (e) => new i(typeof e == "string" ? e : e + "", void 0, n), o = (e, ...t) => new i(e.length === 1 ? e[0] : t.reduce((t, n, r) => t + ((e) => {
	if (!0 === e._$cssResult$) return e.cssText;
	if (typeof e == "number") return e;
	throw Error("Value passed to 'css' function must be a 'css' function result: " + e + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
})(n) + e[r + 1], e[0]), e, n), s = (n, r) => {
	if (t) n.adoptedStyleSheets = r.map((e) => e instanceof CSSStyleSheet ? e : e.styleSheet);
	else for (let t of r) {
		let r = document.createElement("style"), i = e.litNonce;
		i !== void 0 && r.setAttribute("nonce", i), r.textContent = t.cssText, n.appendChild(r);
	}
}, c = t ? (e) => e : (e) => e instanceof CSSStyleSheet ? ((e) => {
	let t = "";
	for (let n of e.cssRules) t += n.cssText;
	return a(t);
})(e) : e, { is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: f, getOwnPropertySymbols: p, getPrototypeOf: m } = Object, h = globalThis, ee = h.trustedTypes, te = ee ? ee.emptyScript : "", ne = h.reactiveElementPolyfillSupport, g = (e, t) => e, re = {
	toAttribute(e, t) {
		switch (t) {
			case Boolean:
				e = e ? te : null;
				break;
			case Object:
			case Array: e = e == null ? e : JSON.stringify(e);
		}
		return e;
	},
	fromAttribute(e, t) {
		let n = e;
		switch (t) {
			case Boolean:
				n = e !== null;
				break;
			case Number:
				n = e === null ? null : Number(e);
				break;
			case Object:
			case Array: try {
				n = JSON.parse(e);
			} catch {
				n = null;
			}
		}
		return n;
	}
}, ie = (e, t) => !l(e, t), ae = {
	attribute: !0,
	type: String,
	converter: re,
	reflect: !1,
	useDefault: !1,
	hasChanged: ie
};
Symbol.metadata ??= Symbol("metadata"), h.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var _ = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = ae) {
		if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
			let n = Symbol(), r = this.getPropertyDescriptor(e, n, t);
			r !== void 0 && u(this.prototype, e, r);
		}
	}
	static getPropertyDescriptor(e, t, n) {
		let { get: r, set: i } = d(this.prototype, e) ?? {
			get() {
				return this[t];
			},
			set(e) {
				this[t] = e;
			}
		};
		return {
			get: r,
			set(t) {
				let a = r?.call(this);
				i?.call(this, t), this.requestUpdate(e, a, n);
			},
			configurable: !0,
			enumerable: !0
		};
	}
	static getPropertyOptions(e) {
		return this.elementProperties.get(e) ?? ae;
	}
	static _$Ei() {
		if (this.hasOwnProperty(g("elementProperties"))) return;
		let e = m(this);
		e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
	}
	static finalize() {
		if (this.hasOwnProperty(g("finalized"))) return;
		if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(g("properties"))) {
			let e = this.properties, t = [...f(e), ...p(e)];
			for (let n of t) this.createProperty(n, e[n]);
		}
		let e = this[Symbol.metadata];
		if (e !== null) {
			let t = litPropertyMetadata.get(e);
			if (t !== void 0) for (let [e, n] of t) this.elementProperties.set(e, n);
		}
		this._$Eh = /* @__PURE__ */ new Map();
		for (let [e, t] of this.elementProperties) {
			let n = this._$Eu(e, t);
			n !== void 0 && this._$Eh.set(n, e);
		}
		this.elementStyles = this.finalizeStyles(this.styles);
	}
	static finalizeStyles(e) {
		let t = [];
		if (Array.isArray(e)) {
			let n = new Set(e.flat(1 / 0).reverse());
			for (let e of n) t.unshift(c(e));
		} else e !== void 0 && t.push(c(e));
		return t;
	}
	static _$Eu(e, t) {
		let n = t.attribute;
		return !1 === n ? void 0 : typeof n == "string" ? n : typeof e == "string" ? e.toLowerCase() : void 0;
	}
	constructor() {
		super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
	}
	_$Ev() {
		this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
	}
	addController(e) {
		(this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
	}
	removeController(e) {
		this._$EO?.delete(e);
	}
	_$E_() {
		let e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
		for (let n of t.keys()) this.hasOwnProperty(n) && (e.set(n, this[n]), delete this[n]);
		e.size > 0 && (this._$Ep = e);
	}
	createRenderRoot() {
		let e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
		return s(e, this.constructor.elementStyles), e;
	}
	connectedCallback() {
		this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
	}
	enableUpdating(e) {}
	disconnectedCallback() {
		this._$EO?.forEach((e) => e.hostDisconnected?.());
	}
	attributeChangedCallback(e, t, n) {
		this._$AK(e, n);
	}
	_$ET(e, t) {
		let n = this.constructor.elementProperties.get(e), r = this.constructor._$Eu(e, n);
		if (r !== void 0 && !0 === n.reflect) {
			let i = (n.converter?.toAttribute === void 0 ? re : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? re : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? ie)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
			this.C(e, t, n);
		}
		!1 === this.isUpdatePending && (this._$ES = this._$EP());
	}
	C(e, t, { useDefault: n, reflect: r, wrapped: i }, a) {
		n && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), !0 !== i || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || n || (t = void 0), this._$AL.set(e, t)), !0 === r && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
	}
	async _$EP() {
		this.isUpdatePending = !0;
		try {
			await this._$ES;
		} catch (e) {
			Promise.reject(e);
		}
		let e = this.scheduleUpdate();
		return e != null && await e, !this.isUpdatePending;
	}
	scheduleUpdate() {
		return this.performUpdate();
	}
	performUpdate() {
		if (!this.isUpdatePending) return;
		if (!this.hasUpdated) {
			if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
				for (let [e, t] of this._$Ep) this[e] = t;
				this._$Ep = void 0;
			}
			let e = this.constructor.elementProperties;
			if (e.size > 0) for (let [t, n] of e) {
				let { wrapped: e } = n, r = this[t];
				!0 !== e || this._$AL.has(t) || r === void 0 || this.C(t, void 0, n, r);
			}
		}
		let e = !1, t = this._$AL;
		try {
			e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((e) => e.hostUpdate?.()), this.update(t)) : this._$EM();
		} catch (t) {
			throw e = !1, this._$EM(), t;
		}
		e && this._$AE(t);
	}
	willUpdate(e) {}
	_$AE(e) {
		this._$EO?.forEach((e) => e.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
	}
	_$EM() {
		this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
	}
	get updateComplete() {
		return this.getUpdateComplete();
	}
	getUpdateComplete() {
		return this._$ES;
	}
	shouldUpdate(e) {
		return !0;
	}
	update(e) {
		this._$Eq &&= this._$Eq.forEach((e) => this._$ET(e, this[e])), this._$EM();
	}
	updated(e) {}
	firstUpdated(e) {}
};
_.elementStyles = [], _.shadowRootOptions = { mode: "open" }, _[g("elementProperties")] = /* @__PURE__ */ new Map(), _[g("finalized")] = /* @__PURE__ */ new Map(), ne?.({ ReactiveElement: _ }), (h.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var oe = globalThis, se = (e) => e, v = oe.trustedTypes, ce = v ? v.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, le = "$lit$", y = `lit$${Math.random().toFixed(9).slice(2)}$`, b = "?" + y, ue = `<${b}>`, x = document, S = () => x.createComment(""), C = (e) => e === null || typeof e != "object" && typeof e != "function", de = Array.isArray, fe = (e) => de(e) || typeof e?.[Symbol.iterator] == "function", pe = "[ 	\n\f\r]", w = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, me = /-->/g, he = />/g, T = RegExp(`>|${pe}(?:([^\\s"'>=/]+)(${pe}*=${pe}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), ge = /'/g, _e = /"/g, ve = /^(?:script|style|textarea|title)$/i, E = ((e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}))(1), D = Symbol.for("lit-noChange"), O = Symbol.for("lit-nothing"), ye = /* @__PURE__ */ new WeakMap(), k = x.createTreeWalker(x, 129);
function be(e, t) {
	if (!de(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return ce === void 0 ? t : ce.createHTML(t);
}
var xe = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = w;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === w ? c[1] === "!--" ? o = me : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = T) : (ve.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = T) : o = he : o === T ? c[0] === ">" ? (o = i ?? w, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? T : c[3] === "\"" ? _e : ge) : o === _e || o === ge ? o = T : o === me || o === he ? o = w : (o = T, i = void 0);
		let d = o === T && e[t + 1].startsWith("/>") ? " " : "";
		a += o === w ? n + ue : l >= 0 ? (r.push(s), n.slice(0, l) + le + n.slice(l) + y + d) : n + y + (l === -2 ? t : d);
	}
	return [be(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, Se = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = xe(t, n);
		if (this.el = e.createElement(l, r), k.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = k.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(le)) {
					let t = u[o++], n = i.getAttribute(e).split(y), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? we : r[1] === "?" ? Te : r[1] === "@" ? Ee : M
					}), i.removeAttribute(e);
				} else e.startsWith(y) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (ve.test(i.tagName)) {
					let e = i.textContent.split(y), t = e.length - 1;
					if (t > 0) {
						i.textContent = v ? v.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], S()), k.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], S());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === b) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(y, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += y.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = x.createElement("template");
		return n.innerHTML = e, n;
	}
};
function A(e, t, n = e, r) {
	if (t === D) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = C(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = A(e, i._$AS(e, t.values), i, r)), t;
}
var Ce = class {
	constructor(e, t) {
		this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
	}
	get parentNode() {
		return this._$AM.parentNode;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	u(e) {
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? x).importNode(t, !0);
		k.currentNode = r;
		let i = k.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new j(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new De(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = k.nextNode(), a++);
		}
		return k.currentNode = x, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, j = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = O, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
	}
	get parentNode() {
		let e = this._$AA.parentNode, t = this._$AM;
		return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
	}
	get startNode() {
		return this._$AA;
	}
	get endNode() {
		return this._$AB;
	}
	_$AI(e, t = this) {
		e = A(this, e, t), C(e) ? e === O || e == null || e === "" ? (this._$AH !== O && this._$AR(), this._$AH = O) : e !== this._$AH && e !== D && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? fe(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== O && C(this._$AH) ? this._$AA.nextSibling.data = e : this.T(x.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = Se.createElement(be(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new Ce(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = ye.get(e.strings);
		return t === void 0 && ye.set(e.strings, t = new Se(e)), t;
	}
	k(t) {
		de(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(S()), this.O(S()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = se(e).nextSibling;
			se(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, M = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = O, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = O;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = A(this, e, t, 0), a = !C(e) || e !== this._$AH && e !== D, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = A(this, r[n + o], t, o), s === D && (s = this._$AH[o]), a ||= !C(s) || s !== this._$AH[o], s === O ? e = O : e !== O && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === O ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, we = class extends M {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === O ? void 0 : e;
	}
}, Te = class extends M {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== O);
	}
}, Ee = class extends M {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = A(this, e, t, 0) ?? O) === D) return;
		let n = this._$AH, r = e === O && n !== O || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== O && (n === O || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, De = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		A(this, e);
	}
}, Oe = {
	M: le,
	P: y,
	A: b,
	C: 1,
	L: xe,
	R: Ce,
	D: fe,
	V: A,
	I: j,
	H: M,
	N: Te,
	U: Ee,
	B: we,
	F: De
};
(0, oe.litHtmlPolyfillSupport)?.(Se, j), (oe.litHtmlVersions ??= []).push("3.3.3");
var ke = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new j(t.insertBefore(S(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, Ae = globalThis, N = class extends _ {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = ke(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return D;
	}
};
N._$litElement$ = !0, N.finalized = !0, Ae.litElementHydrateSupport?.({ LitElement: N }), (0, Ae.litElementPolyfillSupport)?.({ LitElement: N }), (Ae.litElementVersions ??= []).push("4.2.2");
// src/logic/format.ts
var je = [
	"Mo",
	"Di",
	"Mi",
	"Do",
	"Fr",
	"Sa",
	"So"
], Me = [
	"Montag",
	"Dienstag",
	"Mittwoch",
	"Donnerstag",
	"Freitag",
	"Samstag",
	"Sonntag"
], Ne = [
	"Januar",
	"Februar",
	"März",
	"April",
	"Mai",
	"Juni",
	"Juli",
	"August",
	"September",
	"Oktober",
	"November",
	"Dezember"
], Pe = (e) => String(e).padStart(2, "0");
function Fe(e) {
	return Math.round(e * 60);
}
function P(e) {
	let t = Math.abs(Fe(e)), n = `${Math.floor(t / 60)}:${Pe(t % 60)}`;
	return Fe(e) < 0 ? `−${n}` : n;
}
function F(e) {
	let t = Fe(e);
	return t === 0 ? "±0:00" : `${t > 0 ? "+" : ""}${P(e)}`;
}
function Ie(e) {
	return je[e] ?? "";
}
function I(e) {
	let [, t, n] = e.split("-");
	return `${n}.${t}.`;
}
function Le(e) {
	let [t, n, r] = e.split("-").map(Number), i = new Date(Date.UTC(t, n - 1, r)), a = i.getUTCDay() || 7;
	i.setUTCDate(i.getUTCDate() + 4 - a);
	let o = Date.UTC(i.getUTCFullYear(), 0, 1);
	return Math.ceil(((i.getTime() - o) / 864e5 + 1) / 7);
}
function Re(e, t) {
	return `KW ${Le(e)} · ${I(e)}–${I(t)}${t.slice(0, 4)}`;
}
function ze(e) {
	let [t, n, r] = e.split("-").map(Number);
	return (new Date(Date.UTC(t, n - 1, r)).getUTCDay() + 6) % 7;
}
function L(e) {
	return Me[ze(e)];
}
function Be(e, t, n) {
	let [r, i] = [e, t].map((e) => e.split("-").map(Number)), a = (e) => Ne[e[1] - 1], o = r[1] === i[1] ? `${r[2]}.` : `${r[2]}. ${a(r)}`, s = r[1] === i[1] ? "–" : " – ", c = t.slice(0, 4) === n.slice(0, 4) ? "" : ` ${i[0]}`;
	return `${o}${s}${i[2]}. ${a(i)}${c}`;
}
// src/logic/week.ts
var Ve = 864e5, R = (e) => {
	let [t, n, r] = e.split("-").map(Number);
	return Date.UTC(t, n - 1, r);
};
function z(e, t) {
	return new Date(R(e) + t * Ve).toISOString().slice(0, 10);
}
function He(e, t) {
	return Math.round((R(t) - R(e)) / Ve);
}
function Ue(e, t) {
	return z(e, 7 * t);
}
function We(e, t) {
	return t >= e && t < Ue(e, 1);
}
// src/logic/edit.ts
var Ge = /^(\d{1,2})[:.]?(\d{2})$/;
function B(e) {
	let [, t, n] = Ge.exec(e.trim()) ?? [];
	return !n || Number(t) > 23 || Number(n) > 59 ? null : `${t.padStart(2, "0")}:${n}`;
}
function Ke(e) {
	return B(e) !== null;
}
function qe(e, t, n) {
	return n < t ? z(e, 1) : e;
}
var V = (e, t) => e === void 0 ? t : B(e) ?? e;
function H(e, t) {
	let n = e.end_date === null ? void 0 : He(e.date, e.end_date), r = t.startDay ?? 0, i = t.end !== void 0 && Ke(t.end) && V(t.end, "") < V(t.start, e.start_time), a = i && (n === void 0 || n === r);
	return {
		start: r,
		end: t.endDay ?? (a ? r + 1 : n ?? r),
		stored: n ?? 0,
		before: i
	};
}
function Je(e, t) {
	let n = { session_id: e.id }, r = H(e, t), i = (t, n) => `${z(e.date, t)} ${n}:00`;
	if (t.start !== void 0 || t.startDay !== void 0) {
		let a = i(r.start, V(t.start, e.start_time));
		a !== i(0, e.start_time) && (n.start = a);
	}
	if (t.end !== void 0 || t.endDay !== void 0) {
		let a = V(t.end, e.end_time ?? ""), o = i(r.end, a), s = e.end_time === null ? "" : i(r.stored, e.end_time);
		a !== "" && o !== s && (n.end = o);
	}
	return t.note !== void 0 && t.note !== e.note && (n.note = t.note), Object.keys(n).length > 1 ? n : null;
}
function Ye(e, t) {
	let n = Je(e, t);
	return n !== null && ("start" in n || "end" in n);
}
function Xe(e, t, n) {
	let r = B(t), i = B(n);
	if (r === null || i === null) return null;
	let a = (e) => Number(e.slice(0, 2)) * 60 + Number(e.slice(3)), o = e * 1440 + a(i) - a(r);
	return o > 0 ? P(o / 60) : null;
}
function Ze(e) {
	return e === null ? "" : P(e / 60);
}
function Qe(e) {
	return e.credit_date === null ? void 0 : e.credit_date !== e.date;
}
function $e(e, t) {
	let n = { session_id: e.id };
	t.credit !== void 0 && t.credit === e.no_credit && (n.no_credit = !t.credit);
	let r = t.hours?.trim();
	return r !== void 0 && r !== Ze(e.employer_minutes) && (r === "" ? n.clear_employer_credit = !0 : n.employer_credit_hours = r), e.crosses_cutoff && !e.too_long && !Ye(e, t) && t.nextDay !== void 0 && t.nextDay !== Qe(e) && (n.credit_next_day = t.nextDay), Object.keys(n).length > 1 ? n : null;
}
var et = "arbeitszeit", tt = "Validation error: ";
function U(e, t) {
	if (typeof e == "string" && e) return e;
	if (e instanceof Error && e.message) return e.message;
	if (typeof e == "object" && e) {
		let n = e;
		if (t && n.translation_domain === et && typeof n.translation_key == "string") {
			let e = t(`component.${et}.exceptions.${n.translation_key}.message`, n.translation_placeholders ?? {});
			if (e) return e;
		}
		if (typeof n.message == "string" && n.message) return n.message.startsWith(tt) ? n.message.slice(18) : n.message;
	}
	return "Unbekannter Fehler";
}
// src/view/form.ts
var W = (e, t, n, r = "") => E`<button type="button" class=${r} data-action=${e} @click=${n}>
    ${t}
  </button>`;
function G(e, t, n, r, { type: i = "text", mode: a = "text", placeholder: o = "", cls: s = "" } = {}) {
	return E`<label class="field ${s}"
    >${t}
    <input
      type=${i}
      inputmode=${a}
      placeholder=${o}
      autocomplete="off"
      data-field=${e}
      .value=${n}
      @input=${(e) => r(e.target.value)}
  /></label>`;
}
function nt(e) {
	let { value: t, selectionStart: n, selectionEnd: r } = e, i = t.replace(/[,.]/g, ":");
	return i === t ? t : (e.value = i, e.setSelectionRange(n, r), i);
}
var K = (e, t, n, r) => E`<label class="field time"
    >${t}
    <input
      type="text"
      inputmode="numeric"
      placeholder="HH:MM"
      autocomplete="off"
      data-field=${e}
      .value=${n}
      @input=${(e) => r(nt(e.target))}
      @blur=${(e) => {
	let t = e.target, n = B(t.value);
	n !== null && n !== t.value && queueMicrotask(() => {
		t.isConnected && (t.value = n, r(n));
	});
}}
  /></label>`, rt = (e, t, n, r) => E`<label class="check"
    ><input
      type="checkbox"
      data-field=${e}
      .checked=${n}
      @change=${(e) => r(e.target.checked)}
    />
    ${t}</label
  >`, q = (e) => e ? E`<div class="error" data-error role="alert">${e}</div>` : O, it = "Bitte die Uhrzeit als HH:MM eingeben.", J = class extends N {
	static properties = {
		hass: { attribute: !1 },
		_error: { state: !0 }
	};
	_sending = !1;
	createRenderRoot() {
		return this;
	}
	async send(e) {
		if (this._sending) return !1;
		this._sending = !0, this._error = void 0;
		try {
			return await e(), !0;
		} catch (e) {
			return this._error = U(e, (e, t) => this.hass.localize(e, t)), !1;
		} finally {
			this._sending = !1;
		}
	}
	service(e, t) {
		return this.hass.callService("arbeitszeit", e, t);
	}
	get dirty() {
		return !1;
	}
	async focusOn(e) {
		await this.updateComplete, this.querySelector(e)?.focus();
	}
	emit(e, t = "") {
		this.dispatchEvent(new CustomEvent(e, { detail: t }));
	}
}, at = 1e3, ot = 1e4, st = {
	inaktiv: "Inaktiv",
	arbeitet: "Arbeitet",
	weg: "Weg",
	nachfrage: "Nachfrage",
	einsatz: "Einsatz"
}, ct = class extends J {
	static properties = {
		...J.properties,
		current: { attribute: !1 },
		reload: { attribute: !1 },
		lock: { attribute: !1 }
	};
	willUpdate(e) {
		if (!e.has("current")) return;
		let t = e.get("current"), n = this.current, r = t && t.running?.id !== n.running?.id;
		this.lock.awaiting ? (this.lock.awaiting = this.lock.running = !1, this.lock.until = performance.now() + at) : (r && (this.lock.until = Math.max(this.lock.until, performance.now() + at)), (r || t && t.status !== n.status) && (this._error = void 0));
	}
	_wait(e) {
		Object.assign(this.lock, e, { until: performance.now() + ot }), setTimeout(() => this.requestUpdate(), ot), this.requestUpdate();
	}
	async _tap(e) {
		if (performance.now() < this.lock.until) return;
		let t = this.current.token, n = {};
		this._wait({
			tap: n,
			running: !0,
			awaiting: !1
		}), this._error = void 0;
		let r;
		try {
			await this.hass.callWS({
				type: "arbeitszeit/start_stop",
				action: e,
				shown: t
			});
		} catch (e) {
			r = U(e, (e, t) => this.hass.localize(e, t));
		}
		this.lock.tap === n && (this._error = r, this._wait({ awaiting: !0 }), this.reload());
	}
	_held(e) {
		e.repeat && (e.key === "Enter" || e.key === " ") && e.preventDefault();
	}
	_since(e) {
		return `seit ${e.started_today ? "" : `${L(e.date)}, `}${e.start_time} · ${P(e.worked_h)} h`;
	}
	_button(e) {
		let t = e ? "stop" : "start";
		return E`<button
      type="button"
      class=${e ? "" : "primary"}
      data-action=${t}
      aria-disabled=${!!this.lock.running && performance.now() < this.lock.until}
      @click=${() => this._tap(t)}
      @keydown=${this._held}
    >
      ${e ? "Stoppen" : "Starten"}
    </button>`;
	}
	render() {
		let { status: e, running: t } = this.current;
		return E`<div class="status-bar">
      <span class="dot ${e}" aria-hidden="true"></span>
      <span class="what"
        ><strong role="status" data-status>${st[e]}</strong>
        ${t ? E`<span class="meta">${this._since(t)}</span>` : O}</span
      >
      ${e === "einsatz" ? O : this._button(t)}
      ${q(this._error)}
    </div>`;
	}
}, lt = o`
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
`;
customElements.get("arbeitszeit-status-bar") || customElements.define("arbeitszeit-status-bar", ct);
// node_modules/lit-html/directive.js
var ut = {
	ATTRIBUTE: 1,
	CHILD: 2,
	PROPERTY: 3,
	BOOLEAN_ATTRIBUTE: 4,
	EVENT: 5,
	ELEMENT: 6
}, dt = (e) => (...t) => ({
	_$litDirective$: e,
	values: t
}), ft = class {
	constructor(e) {}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AT(e, t, n) {
		this._$Ct = e, this._$AM = t, this._$Ci = n;
	}
	_$AS(e, t) {
		return this.update(e, t);
	}
	update(e, t) {
		return this.render(...t);
	}
}, { I: pt } = Oe, mt = (e) => e, ht = () => document.createComment(""), Y = (e, t, n) => {
	let r = e._$AA.parentNode, i = t === void 0 ? e._$AB : t._$AA;
	if (n === void 0) n = new pt(r.insertBefore(ht(), i), r.insertBefore(ht(), i), e, e.options);
	else {
		let t = n._$AB.nextSibling, a = n._$AM, o = a !== e;
		if (o) {
			let t;
			n._$AQ?.(e), n._$AM = e, n._$AP !== void 0 && (t = e._$AU) !== a._$AU && n._$AP(t);
		}
		if (t !== i || o) {
			let e = n._$AA;
			for (; e !== t;) {
				let t = mt(e).nextSibling;
				mt(r).insertBefore(e, i), e = t;
			}
		}
	}
	return n;
}, X = (e, t, n = e) => (e._$AI(t, n), e), gt = {}, _t = (e, t = gt) => e._$AH = t, vt = (e) => e._$AH, yt = (e) => {
	e._$AR(), e._$AA.remove();
}, bt = (e, t, n) => {
	let r = /* @__PURE__ */ new Map();
	for (let i = t; i <= n; i++) r.set(e[i], i);
	return r;
}, xt = dt(class extends ft {
	constructor(e) {
		if (super(e), e.type !== ut.CHILD) throw Error("repeat() can only be used in text expressions");
	}
	dt(e, t, n) {
		let r;
		n === void 0 ? n = t : t !== void 0 && (r = t);
		let i = [], a = [], o = 0;
		for (let t of e) i[o] = r ? r(t, o) : o, a[o] = n(t, o), o++;
		return {
			values: a,
			keys: i
		};
	}
	render(e, t, n) {
		return this.dt(e, t, n).values;
	}
	update(e, [t, n, r]) {
		let i = vt(e), { values: a, keys: o } = this.dt(t, n, r);
		if (!Array.isArray(i)) return this.ut = o, a;
		let s = this.ut ??= [], c = [], l, u, d = 0, f = i.length - 1, p = 0, m = a.length - 1;
		for (; d <= f && p <= m;) if (i[d] === null) d++;
		else if (i[f] === null) f--;
		else if (s[d] === o[p]) c[p] = X(i[d], a[p]), d++, p++;
		else if (s[f] === o[m]) c[m] = X(i[f], a[m]), f--, m--;
		else if (s[d] === o[m]) c[m] = X(i[d], a[m]), Y(e, c[m + 1], i[d]), d++, m--;
		else if (s[f] === o[p]) c[p] = X(i[f], a[p]), Y(e, i[d], i[f]), f--, p++;
		else if (l === void 0 && (l = bt(o, p, m), u = bt(s, d, f)), l.has(s[d])) {
			if (l.has(s[f])) {
				let t = u.get(o[p]), n = t === void 0 ? null : i[t];
				if (n === null) {
					let t = Y(e, i[d]);
					X(t, a[p]), c[p] = t;
				} else c[p] = X(n, a[p]), Y(e, i[d], n), i[t] = null;
				p++;
			} else yt(i[f]), f--;
		} else yt(i[d]), d++;
		for (; p <= m;) {
			let t = Y(e, c[m + 1]);
			X(t, a[p]), c[p++] = t;
		}
		for (; d <= f;) {
			let e = i[d++];
			e !== null && yt(e);
		}
		return this.ut = o, _t(e, c), D;
	}
}), St = "/arbeitszeit", Ct = (e) => !!e.panels?.arbeitszeit && location.pathname.split("/")[1] !== "arbeitszeit";
function wt(e) {
	e.composedPath().some((e) => e instanceof HTMLButtonElement) || e.ctrlKey || e.metaKey || e.shiftKey || (e.preventDefault(), history.pushState(null, "", St), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } })));
}
// src/cards/base.ts
var Tt = 6e4, Z = o`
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
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-left: auto;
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
  input {
    font: inherit;
    padding: 8px;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
  }
  @container (max-width: 400px) {
    .card {
      padding: 8px 10px 12px;
    }
    .buttons {
      width: 100%;
      margin-left: 0;
    }
    .buttons button {
      flex: 1;
    }
  }
`, Q = class extends N {
	static properties = {
		hass: { attribute: !1 },
		_config: { state: !0 },
		_data: { state: !0 },
		_error: { state: !0 },
		_actionError: { state: !0 }
	};
	_unsubscribe;
	_subscribing = !1;
	_timer;
	_started = !1;
	_request = 0;
	keepsData = !1;
	accepts(e) {
		return !0;
	}
	failed() {}
	opensPanel = !1;
	setConfig(e) {
		this._config = { ...e }, this._started = !1, this._load();
	}
	getCardSize() {
		return 3;
	}
	getGridOptions() {
		return {
			columns: 12,
			min_columns: 4
		};
	}
	connectedCallback() {
		super.connectedCallback(), this._timer = setInterval(this._refresh, Tt), this._subscribe();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), clearInterval(this._timer), this._unsubscribe?.(), this._unsubscribe = void 0;
	}
	_refresh = () => {
		this._load();
	};
	async _subscribe() {
		let e = this.hass;
		if (!(!e?.connection || this._unsubscribe || this._subscribing)) {
			this._subscribing = !0;
			try {
				let t = await e.connection.subscribeMessage(this._refresh, { type: "arbeitszeit/subscribe" });
				this.isConnected ? this._unsubscribe = t : t();
			} catch {} finally {
				this._subscribing = !1;
			}
		}
	}
	willUpdate(e) {
		e.has("hass") && this.hass && (this._subscribe(), this._started || this._load());
	}
	async _load() {
		if (!this.hass || !this._config) return;
		if (!this._started) try {
			await this.hass.loadBackendTranslation("exceptions", "arbeitszeit");
		} catch {}
		this._started = !0;
		let e = ++this._request;
		try {
			let t = await this.hass.callWS(this.message());
			if (e !== this._request || !this.accepts(t)) return;
			this._data = t, this._error = void 0;
		} catch (t) {
			if (e !== this._request) return;
			this.failed(), this._error = U(t);
		}
	}
	_link(e) {
		return Ct(this.hass) ? E`<a class="open" href="/arbeitszeit">${e}</a>` : e;
	}
	_barLock = { until: 0 };
	_reload = () => {
		this._load();
	};
	_errorText(e) {
		return U(e, (e, t) => this.hass.localize(e, t));
	}
	async _act(e) {
		this._actionError = void 0;
		try {
			await e();
		} catch (e) {
			this._actionError = this._errorText(e);
			return;
		}
		await this._load();
	}
	_flag(e) {
		return this._config?.[e] !== !1;
	}
	_renderError(e) {
		return e ? E`<div class="error" data-error role="alert">${e}</div>` : O;
	}
	render() {
		let e = this._config?.title ?? this.defaultTitle, t, n = this.keepsData && this._data !== void 0;
		t = !this.hass || this._error && !n ? E`<div class="unavailable" data-unavailable>
        ${this._error || "Warte auf Home Assistant …"}
      </div>` : this._data ? E`${this._renderError(this._error)}${this._renderError(this._actionError)}${this.body(this._data)}` : E`<p class="meta">Lädt …</p>`;
		let r = this.opensPanel && this._data !== void 0 && Ct(this.hass);
		return E`<div
      class="card ${r ? "linked" : ""}"
      @click=${r ? wt : O}
    >
      ${e ? E`<h2 class="title">${e}</h2>` : O}${t}
    </div>`;
	}
	static styles = Z;
}, Et = 1440;
function Dt(e) {
	return {
		from: Math.min(360, ...e.map((e) => Math.floor(e.from / 60) * 60)),
		to: Et
	};
}
function Ot(e, t) {
	return (e - t.from) / (t.to - t.from) * 100;
}
function kt(e, t) {
	let n = Ot(e.from, t), r = Math.max(Ot(e.to, t) - n, .8);
	return `left:${n.toFixed(2)}%;width:${r.toFixed(2)}%`;
}
function At(e) {
	let t = (e) => String(e).padStart(2, "0");
	return `${t(Math.floor(e / 60))}:${t(e % 60)}`;
}
// src/view/labels.ts
var jt = {
	urlaub: "Urlaub",
	krank: "Krank",
	gleittag: "Gleittag",
	buerotag: "Bürotag",
	sonstiges: "Sonstiges"
}, Mt = {
	work: "Arbeit",
	einsatz: "Einsatz"
}, Nt = "Gelöscht", Pt = {
	work: "Arbeit",
	einsatz: "Einsatz",
	absence: "Urlaub oder krank",
	booking: "Gebuchte Stunden"
}, Ft = class extends J {
	static properties = {
		...J.properties,
		day: { attribute: !1 },
		_open: { state: !0 },
		_kind: { state: !0 },
		_entry: { state: !0 },
		_removing: { state: !0 }
	};
	constructor() {
		super(), this._open = !1, this._entry = {}, this._removing = !1;
	}
	get dirty() {
		return Object.keys(this._entry).length > 0;
	}
	async _ask(e) {
		this._removing = e, await this.focusOn(`[data-action=${e ? "cancel-remove" : "remove"}]`);
	}
	_set(e) {
		this._entry = {
			...this._entry,
			...e
		};
	}
	_choose(e) {
		this._kind = e, this._entry = {}, this._removing = !1, this._error = void 0;
	}
	async _submit(e, t, n) {
		await this.send(() => this.service(e, t)) && (this._open = !1, this._leave(), this.emit("az-done", n));
	}
	async _leave() {
		this._choose(), await this.focusOn("[data-action=add]");
	}
	_saveSession(e) {
		let t = B(this._entry.start ?? ""), n = B(this._entry.end ?? "");
		if (!t || !n) return this._error = it;
		let r = this.day.date, i = qe(r, t, n), a = this._entry.note;
		return this._submit("add_session", {
			date: r,
			start: t,
			end: n,
			kind: e,
			...i !== r && { end_date: i },
			...a && { note: a }
		}, "Gespeichert");
	}
	_saveAbsence() {
		let { kind: e = "urlaub", until: t, note: n, force: r } = this._entry;
		return this._submit("add_absence", {
			start_date: this.day.date,
			end_date: t || this.day.date,
			kind: e,
			...n && { note: n },
			...r && { force: r }
		}, "Gespeichert");
	}
	_saveBooking() {
		return this._submit("set_booking", {
			date: this.day.date,
			hours: this._hours(),
			note: this._entry.note ?? this.day.booked_note ?? ""
		}, "Gespeichert");
	}
	_hours() {
		let e = this.day.booked_h;
		return this._entry.hours ?? (e === null ? "" : P(e));
	}
	_renderSessionFields() {
		let e = B(this._entry.start ?? ""), t = B(this._entry.end ?? ""), n = Xe(e && t && t < e ? 1 : 0, e ?? "", t ?? "");
		return E`<div class="fields">
        ${K("start", "Beginn", this._entry.start ?? "", (e) => this._set({ start: e }))}
        ${K("end", "Ende", this._entry.end ?? "", (e) => this._set({ end: e }))}
        ${G("note", "Notiz", this._entry.note ?? "", (e) => this._set({ note: e }), { cls: "grow" })}
      </div>
      ${e && t && t < e ? E`<p class="meta">Ende am Folgetag</p>` : O}
      ${n === null ? O : E`<p class="meta" data-duration>Dauer ${n} h</p>`}`;
	}
	_renderRemove(e, t) {
		let n = { date: this.day.date };
		return E`<div class="line">
      <span>${e}</span>
      <span class="end">
        ${this._removing ? E`${W("confirm-remove", "Wirklich entfernen", () => this._submit(t, n, "Entfernt"), "danger")}
              ${W("cancel-remove", "Nein", () => this._ask(!1))}` : W("remove", "Entfernen", () => this._ask(!0), "danger-text")}
      </span>
    </div>`;
	}
	_renderAbsenceFields() {
		let e = this.day.absence;
		return E`${e ? this._renderRemove(`Eingetragen: ${jt[e] ?? e}`, "delete_absence") : O}
      <div class="fields">
        <label class="field"
          >Art
          <select
            data-field="kind"
            @change=${(e) => this._set({ kind: e.target.value })}
          >
            ${Object.entries(jt).map(([e, t]) => E`<option
                  value=${e}
                  ?selected=${e === (this._entry.kind ?? "urlaub")}
                >
                  ${t}
                </option>`)}
          </select></label
        >
        ${G("until", "Bis", this._entry.until ?? this.day.date, (e) => this._set({ until: e }), { type: "date" })}
        ${G("note", "Notiz", this._entry.note ?? "", (e) => this._set({ note: e }), { cls: "grow" })}
      </div>
      ${rt("force", "Trotzdem eintragen", this._entry.force ?? !1, (e) => this._set({ force: e }))}`;
	}
	_renderBookingFields() {
		let e = this.day.booked_h;
		return E`${e === null ? O : this._renderRemove(`Gebucht: ${P(e)}`, "delete_booking")}
      <div class="fields">
        ${G("hours", "Stunden", this._hours(), (e) => this._set({ hours: e }), { placeholder: "7:00" })}
        ${G("note", "Notiz", this._entry.note ?? this.day.booked_note ?? "", (e) => this._set({ note: e }), { cls: "grow" })}
      </div>`;
	}
	_renderForm(e) {
		let t = () => e === "absence" ? this._saveAbsence() : e === "booking" ? this._saveBooking() : this._saveSession(e);
		return E`<form
      class="editor"
      aria-label="${Pt[e]} für ${L(this.day.date)}"
      @submit=${(e) => {
			e.preventDefault(), t();
		}}
    >
      ${e === "absence" ? this._renderAbsenceFields() : e === "booking" ? this._renderBookingFields() : this._renderSessionFields()}
      ${q(this._error)}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${W("cancel", "Abbrechen", () => this._leave())}
      </div>
    </form>`;
	}
	render() {
		return E`<button
        type="button"
        class="add"
        data-action="add"
        aria-expanded=${this._open}
        @click=${() => {
			this._open = !this._open, this._choose();
		}}
      >
        <span aria-hidden="true">+</span> Für ${L(this.day.date)}
        eintragen
      </button>
      ${this._open ? E`<div class="actions">
              ${Object.entries(Pt).map(([e, t]) => E`<button
                    type="button"
                    data-action="add-${e}"
                    aria-pressed=${this._kind === e}
                    @click=${() => this._choose(e)}
                  >
                    ${t}
                  </button>`)}
            </div>` : O}
      ${this._kind ? this._renderForm(this._kind) : O}`;
	}
};
customElements.get("arbeitszeit-day-entry") || customElements.define("arbeitszeit-day-entry", Ft);
// src/view/day-row.ts
var It = (e) => e.breaks.some((e) => e.status === "pending"), Lt = (e) => e.crosses_cutoff && e.confirmed && !e.no_credit && !e.too_long && e.credit_date === null;
function Rt(e, t) {
	let n = e.worked_h + e.einsatz_credit_h;
	if (e.date === t) return [P(n), "heute"];
	if (!n && (e.date > t || !e.target_h)) return ["–", ""];
	let r = e.absence === "buerotag";
	return [P(n), r ? "" : F(n - e.target_h)];
}
function zt(e, t, n) {
	let r = [];
	if (e.absence && r.push(jt[e.absence] ?? e.absence), e.booked_h !== null) {
		let t = e.diff_h === null ? "" : ` (${F(e.diff_h)})`;
		r.push(`Gebucht ${P(e.booked_h)}${t}`);
	}
	for (let t of e.blocks.filter((t) => t.date !== e.date)) r.push(`${Mt[t.kind]} von ${L(t.date)}, ${t.start_time} Uhr`);
	return t && e.sessions.some(Lt) && r.push("Anrechnungstag fehlt"), e.sessions.some((e) => !e.confirmed) && r.push("Einsatz unbestätigt"), n && e.sessions.some(It) && r.push("Pause offen"), r;
}
function Bt(e, t, n) {
	return E`<span class="track" aria-hidden="true">
    ${[...e.blocks].sort((e, t) => e.kind === t.kind ? 0 : e.kind === "work" ? -1 : 1).map((e) => E`<span
            class="block ${e.kind} ${e.confirmed ? "" : "unconfirmed"}"
            data-block=${e.session_id}
            style=${kt(e, t)}
          ></span
          >${(n ? e.gaps : []).map((e) => E`<span
                class="gap"
                data-gap=${e.break_id}
                style=${kt(e, t)}
              ></span>`)}`)}
  </span>`;
}
function Vt(e, t, n, r, i, a) {
	let o = ze(e.date), [s, c] = Rt(e, t.today), l = zt(e, t.crediting, i), u = o >= 5 && !e.blocks.length && !l.length && s === "–";
	return E`<button
    type="button"
    class="day ${r ? "open" : ""} ${e.date === t.today ? "today" : ""} ${u ? "compact" : ""}"
    data-day=${e.date}
    aria-expanded=${r}
    @click=${a}
  >
    <span class="name"
      >${Ie(o)} ${Number(e.date.slice(8))}.</span
    >
    ${u ? E`<span></span>` : Bt(e, n, i)}
    <span class="sr">
      ${e.blocks.map((e) => `${Mt[e.kind]} ${At(e.from)} bis ${At(e.to)}, `)}
    </span>
    <span class="figures"
      ><strong>${s}</strong> <span class="meta">${c}</span></span
    >
    ${l.length ? E`<span class="notes">${l.join(" · ")}</span>` : O}
  </button>`;
}
// src/view/session-editor.ts
var Ht = class extends J {
	static properties = {
		...J.properties,
		session: { attribute: !1 },
		showBreaks: { attribute: !1 },
		crediting: { attribute: !1 },
		today: { attribute: !1 },
		_draft: { state: !0 },
		_confirming: { state: !0 }
	};
	constructor() {
		super(), this._draft = {}, this._confirming = !1;
	}
	get dirty() {
		return Object.keys(this._draft).length > 0;
	}
	_set(e) {
		this._draft = {
			...this._draft,
			...e
		};
	}
	async _save() {
		let e = this.session, t = e.ends_with_alarm ? {
			...this._draft,
			end: void 0,
			endDay: void 0
		} : this._draft, n = t.start ?? e.start_time, r = t.end ?? e.end_time ?? "";
		if (!Ke(n) || r !== "" && !Ke(r)) return this._error = it;
		if (r === "" && !e.running) return this._error = "Bitte ein Ende eingeben.";
		let i = {
			...Je(e, t),
			...e.kind === "einsatz" && $e(e, t)
		};
		if (!("session_id" in i)) return this._error = "Nichts geändert.";
		let a = {
			type: "arbeitszeit/save_session",
			...i
		};
		await this.send(() => this.hass.callWS(a)) ? this.emit("az-done", "Gespeichert") : this.emit("az-changed");
	}
	async _ask(e) {
		this._confirming = e, await this.focusOn(`[data-action=${e ? "cancel-delete" : "delete"}]`);
	}
	async _delete() {
		this._confirming = !1;
		let e = { session_id: this.session.id };
		await this.send(() => this.service("delete_session", e)) ? this.emit("az-done", Nt) : await this.focusOn("[data-action=delete]");
	}
	async _confirmCall() {
		let e = {
			type: "arbeitszeit/confirm_session",
			session_id: this.session.id
		};
		await this.send(() => this.hass.callWS(e)) && (this.emit("az-changed", "Bestätigt"), await this.focusOn("[data-action=save]"));
	}
	async _setBreak(e, t) {
		let n = {
			type: "arbeitszeit/set_break",
			break_id: e.id,
			deduct: t,
			shown: e.status
		};
		if (!await this.send(() => this.hass.callWS(n))) return this.emit("az-changed");
		this.emit("az-changed", "Gespeichert"), await this.focusOn(`[data-pause="${e.id}"] button`);
	}
	_renderDay(e) {
		let t = H(this.session, this._draft)[e], n = [.../* @__PURE__ */ new Set([
			0,
			1,
			t
		])].sort((e, t) => e - t), r = (t) => this._set(e === "start" ? { startDay: t } : { endDay: t });
		return E`<label class="field"
      >${e === "start" ? "Tag des Beginns" : "Tag des Endes"}
      <select
        data-field="${e}-day"
        @change=${(e) => r(Number(e.target.value))}
      >
        ${n.map((e) => E`<option value=${e} .selected=${e === t}>
              ${L(z(this.session.date, e))}
            </option>`)}
      </select></label
    >`;
	}
	_renderTimes() {
		let e = this.session, t = this._draft, n = H(e, t), r = n.stored > 0 || n.before || t.startDay !== void 0 || t.endDay !== void 0 || e.running && this.today > e.date;
		return E`<div class="fields">
        ${K("start", "Beginn", t.start ?? e.start_time, (e) => this._set({ start: e }))}
        ${r ? this._renderDay("start") : O}
      </div>
      <div class="fields">
        ${e.ends_with_alarm ? E`<p class="meta">
                ${e.alarm_unanswered ? "Ende offen: Bitte die Frage „Einsatz läuft noch?“ am Handy beantworten." : "Endet mit dem Alarm"}
              </p>` : E`${K("end", "Ende", t.end ?? e.end_time ?? "", (e) => this._set({ end: e }))}
              ${r ? this._renderDay("end") : O}`}
      </div>`;
	}
	_renderDuration() {
		let e = this.session, t = this._draft, n = H(e, t), r = t.end ?? e.end_time;
		if (e.ends_with_alarm || r === null || !Ye(e, t) && n.end <= n.start) return O;
		let i = Xe(n.end - n.start, t.start ?? e.start_time, r);
		return i === null ? O : E`<p class="meta" data-duration>Dauer ${i} h</p>`;
	}
	_renderCreditDay() {
		let e = this.session;
		if (!this.crediting) return O;
		if (e.too_long) return E`<p class="warn">
        Zu lang für einen Anrechnungstag: Dieser Einsatz wird nicht angerechnet.
      </p>`;
		let t = Ye(e, this._draft);
		if (!e.crosses_cutoff) {
			if (!e.confirmed || t) return O;
			let n = (this._draft.hours ?? Ze(e.employer_minutes)).trim() ? "" : ", höchstens bis zum Soll";
			return E`<p class="meta">
        Zählt für ${L(e.credit_date)}${n}.
      </p>`;
		}
		if (t) return E`<p class="meta">Anrechnungstag nach dem Speichern wählen</p>`;
		let n = this._draft.nextDay ?? Qe(e), r = (t, r) => E`<label class="check"
        ><input
          type="radio"
          name="credit-${e.id}"
          data-field=${t}
          .checked=${n === r}
          @change=${() => this._set({ nextDay: r })}
        />
        ${L(z(e.date, +!!r))}</label
      >`;
		return E`<fieldset>
        <legend>Anrechnungstag</legend>
        ${r("next-day-no", !1)} ${r("next-day-yes", !0)}
      </fieldset>
      ${n === void 0 ? E`<p class="warn">
              Noch nicht angerechnet: Bitte den Anrechnungstag wählen.
            </p>` : O}`;
	}
	_renderEinsatz() {
		let e = this.session, t = this._draft.credit ?? !e.no_credit;
		return E`${e.confirmed ? O : E`<div class="line">
              <span class="warn">Unbestätigt: zählt noch nicht.</span>
              ${W("confirm-einsatz", "Einsatz bestätigen", () => this._confirmCall())}
            </div>`}
      ${rt("credit", "Als Arbeitszeit anrechnen", t, (e) => this._set({ credit: e }))}
      <div class="fields">
        ${G("hours", "Stunden laut Arbeitgeber (optional)", this._draft.hours ?? Ze(e.employer_minutes), (e) => this._set({ hours: e }), { placeholder: "0:45" })}
      </div>
      ${t ? this._renderCreditDay() : O}`;
	}
	_renderBreak(e) {
		let t = `Pause ${e.start_time}–${e.end_time}`, n = (n, r, i, a) => E`<button
        type="button"
        data-action=${n}
        aria-label="${t}: ${a}"
        @click=${() => this._setBreak(e, i)}
      >
        ${r}
      </button>`, r = e.status === "deducted" ? "Abgezogen" : "Zählt als Arbeit";
		return E`<div class="line" data-pause=${e.id}>
      ${e.status === "pending" ? E`<span>${t} · offen</span>
              ${n("deduct-break", "Abziehen", !0, "abziehen")}
              ${n("keep-break", "War Arbeit", !1, "war Arbeit")}` : E`<span>${t}</span>
              ${n("toggle-break", `${r} ⇄`, e.status !== "deducted", `${r}, umschalten`)}`}
    </div>`;
	}
	render() {
		let e = this.session, t = this._draft;
		return E`<form
      class="editor"
      @submit=${(e) => {
			e.preventDefault(), this._save();
		}}
    >
      ${this._renderTimes()} ${this._renderDuration()}
      <div class="fields">
        ${G("note", "Notiz", t.note ?? e.note, (e) => this._set({ note: e }), { cls: "grow" })}
      </div>
      ${e.kind === "einsatz" ? this._renderEinsatz() : O}
      ${this.showBreaks ? e.breaks.map((e) => this._renderBreak(e)) : O}
      ${q(this._error)}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${W("cancel", "Abbrechen", () => this.emit("az-done"))}
        <span class="end">
          ${this._confirming ? E`${W("confirm-delete", "Wirklich löschen", () => this._delete(), "danger")}
                ${W("cancel-delete", "Nein", () => this._ask(!1))}` : W("delete", "Löschen", () => this._ask(!0), "danger-text")}
        </span>
      </div>
    </form>`;
	}
};
customElements.get("arbeitszeit-session-editor") || customElements.define("arbeitszeit-session-editor", Ht);
// src/view/styles.ts
var Ut = o`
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
`, Wt = {
	this_week: "Diese Woche",
	last_week: "Letzte Woche",
	this_month: "Dieser Monat",
	last_month: "Letzter Monat",
	this_year: "Dieses Jahr",
	last_year: "Letztes Jahr",
	custom: "Eigener Zeitraum"
}, Gt = class extends J {
	static properties = {
		...J.properties,
		today: { attribute: !1 },
		_fields: { state: !0 }
	};
	constructor() {
		super(), this._fields = {};
	}
	get dirty() {
		let { amount: e, reason: t, date: n } = this._fields;
		return [
			e,
			t,
			n
		].some((e) => e !== void 0);
	}
	_set(e) {
		this._fields = {
			...this._fields,
			...e
		};
	}
	_export() {
		let { period: e = "this_month", from: t, to: n } = this._fields, r = e === "custom";
		return this.send(async () => {
			let i = await this.hass.callWS({
				type: "arbeitszeit/export",
				period: e,
				...r && t && { from: t },
				...r && n && { to: n }
			}), a = document.createElement("a");
			a.href = i.url, a.download = i.name, a.click();
		});
	}
	async _adjust() {
		let { amount: e = "", reason: t = "", date: n = this.today } = this._fields;
		if (!e.trim() || !t.trim()) return this._error = "Bitte Stunden und Grund eingeben.";
		if (!n) return this._error = "Bitte ein Datum eingeben.";
		let r = {
			hours: e.trim().replace("−", "-"),
			reason: t,
			date: n
		};
		await this.send(() => this.service("adjust_balance", r)) && this.emit("az-done", "Saldo korrigiert");
	}
	render() {
		let { period: e = "this_month" } = this._fields;
		return E`<div class="menu">
      ${q(this._error)}
      <section
        @input=${(e) => e.stopPropagation()}
        @change=${(e) => e.stopPropagation()}
      >
        <h3>CSV herunterladen</h3>
        <div class="fields">
          <label class="field"
            >Zeitraum
            <select
              data-field="export-period"
              @change=${(e) => this._set({ period: e.target.value })}
            >
              ${Object.entries(Wt).map(([t, n]) => E`<option value=${t} ?selected=${t === e}>
                    ${n}
                  </option>`)}
            </select></label
          >
          ${e === "custom" ? E`${G("export-from", "Von", this._fields.from ?? "", (e) => this._set({ from: e }), { type: "date" })}
                ${G("export-to", "Bis", this._fields.to ?? "", (e) => this._set({ to: e }), { type: "date" })}` : O}
        </div>
        <div class="actions">
          ${W("export", "Herunterladen", () => this._export())}
        </div>
      </section>
      <form
        @submit=${(e) => {
			e.preventDefault(), this._adjust();
		}}
      >
        <h3>Saldo-Korrektur</h3>
        <div class="fields">
          ${G("amount", "Stunden (z. B. −1:30)", this._fields.amount ?? "", (e) => this._set({ amount: e }))}
          ${G("reason", "Grund", this._fields.reason ?? "", (e) => this._set({ reason: e }), { cls: "grow" })}
          ${G("date", "Datum", this._fields.date ?? this.today, (e) => this._set({ date: e }), { type: "date" })}
        </div>
        <div class="actions">
          <button type="submit" data-action="adjust">Korrigieren</button>
        </div>
      </form>
    </div>`;
	}
};
customElements.get("arbeitszeit-week-menu") || customElements.define("arbeitszeit-week-menu", Gt);
// src/view/week-view.ts
var $ = class extends Q {
	static properties = {
		...Q.properties,
		_openDay: { state: !0 },
		_openSession: { state: !0 },
		_menu: { state: !0 },
		_message: { state: !0 },
		_gone: { state: !0 }
	};
	keepsData = !0;
	_weekStart;
	_target;
	constructor() {
		super(), this._menu = !1, this._message = "", this._gone = !1;
	}
	_typing() {
		return [...this.renderRoot?.querySelectorAll("arbeitszeit-session-editor, arbeitszeit-day-entry, arbeitszeit-week-menu") ?? []].some((e) => e.dirty);
	}
	message() {
		let e = "arbeitszeit/week", t = this._target;
		if (!t && this._typing()) return {
			type: e,
			week_start: this._data.week_start
		};
		if (t && "offset" in t) return {
			type: e,
			...t.offset && { week_offset: t.offset }
		};
		let n = t ? t.start : this._weekStart;
		return {
			type: e,
			...n && { week_start: n }
		};
	}
	accepts(e) {
		let t = this._target;
		return !t && this._typing() && e.week_start !== this._data.week_start ? (this._load(), !1) : (t && (this._weekStart = "offset" in t && !t.offset ? void 0 : e.week_start), this._target = void 0, !0);
	}
	failed() {
		this._target = void 0;
	}
	willUpdate(e) {
		super.willUpdate(e);
		let t = this._data, n = e.get("_data");
		n && t && n.week_start !== t.week_start && (this._openDay = this._openSession = void 0, this._message = "", this._gone = !1), e.has("_data") && t && this._openDay === void 0 && (this._openDay = t.days.some((e) => e.date === t.today) ? t.today : null), e.has("_data") && t && this._openSession && (t.days.find((e) => e.date === this._openDay)?.sessions.some((e) => e.id === this._openSession) || (this._openSession = void 0, this._gone = !0));
	}
	_typed = () => {
		this._target && (this._target = void 0, this._load());
	};
	_next(e) {
		if (e === "today") return { offset: 0 };
		let t = this._target;
		return t && "offset" in t ? { offset: t.offset + e } : { start: Ue(t?.start ?? this._data.week_start, e) };
	}
	async _go(e) {
		this._target = this._next(e), this._openDay = void 0, this._openSession = void 0, this._message = "", this._gone = !1, await this._load();
	}
	_toggleDay(e) {
		this._openDay = this._openDay === e ? null : e, this._openSession = void 0, this._message = "", this._gone = !1;
	}
	_toggleSession(e) {
		this._openSession = this._openSession === e ? void 0 : e, this._message = "", this._gone = !1;
	}
	_changed = (e) => {
		this._message = e.detail, this._load();
	};
	async _closeSession(e, t) {
		this._openSession = void 0, this._message = e.detail, await this._load(), this._gone = !1, await this.updateComplete;
		let n = e.detail !== "Gelöscht" && this.renderRoot.querySelector(`[data-session="${t}"]`), r = `[data-day="${this._openDay}"]`;
		(n || this.renderRoot.querySelector(r))?.focus();
	}
	_renderNav(e) {
		return E`<nav class="weeknav">
        <button
          type="button"
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${() => this._go(-1)}
        >
          ‹
        </button>
        <span class="label"
          >${Be(e.week_start, e.week_end, e.today)}</span
        >
        <button
          type="button"
          data-action="next-week"
          aria-label="Nächste Woche"
          @click=${() => this._go(1)}
        >
          ›
        </button>
        ${We(e.week_start, e.today) ? O : W("this-week", "Heute", () => this._go("today"))}
        <button
          type="button"
          class="end"
          data-action="menu"
          aria-label="CSV und Saldo-Korrektur"
          aria-expanded=${this._menu}
          @click=${() => this._menu = !this._menu}
        >
          ⋯
        </button>
      </nav>
      ${this._menu ? E`<arbeitszeit-week-menu
              @input=${this._typed}
              @change=${this._typed}
              .hass=${this.hass}
              .today=${e.today}
              @az-done=${async (e) => {
			this._menu = !1, this._changed(e), await this.updateComplete, this.renderRoot.querySelector("[data-action=menu]")?.focus();
		}}
            ></arbeitszeit-week-menu>` : O}`;
	}
	_renderTotals(e) {
		let t = We(e.week_start, e.today);
		return E`<div class="totals">
      <strong
        >${P(e.totals.worked_h + e.totals.credit_h)}</strong
      >
      <span class="meta"
        >von ${P(e.totals.target_h)}
        h${t ? ` diese Woche · Saldo bis gestern ${F(e.balance_h)} h` : ""}</span
      >
    </div>`;
	}
	_renderAxis(e) {
		let t = [];
		for (let n = 6; n * 60 <= e.to; n += 6) n * 60 >= e.from && t.push(n);
		return E`<div class="axis" aria-hidden="true">
      <span class="scale">
        ${t.map((t) => {
			let n = Ot(t * 60, e), r = n < 5 ? 0 : n > 95 ? 100 : 50;
			return E`<span
            style="left:${n.toFixed(2)}%;transform:translateX(-${r}%)"
            >${t > 24 ? t - 24 : t}</span
          >`;
		})}
      </span>
    </div>`;
	}
	_renderSession(e) {
		let t = this._openSession === e.id, n = e.end_date ? He(e.date, e.end_date) : 0, r = this._flag("show_breaks") ? e.breaks.length : 0, i = It(e) ? " (offen)" : "", a = [
			`${Mt[e.kind]}${e.confirmed ? "" : " (unbestätigt)"}`,
			r ? `${r} ${r === 1 ? "Pause" : "Pausen"}${i}` : "",
			e.note
		];
		return E`<button
        type="button"
        class="row ${e.kind}"
        data-session=${e.id}
        aria-expanded=${t}
        @click=${() => this._toggleSession(e.id)}
      >
        <strong
          >${e.start_time}–${e.end_time ?? "läuft"}${n ? ` (+${n} Tag${n > 1 ? "e" : ""})` : ""}</strong
        >
        <span class="meta">${a.filter(Boolean).join(" · ")}</span>
        <span class="end" aria-hidden="true">✎</span>
      </button>
      ${t ? E`<arbeitszeit-session-editor
              data-editor=${e.id}
              .hass=${this.hass}
              .session=${e}
              .showBreaks=${this._flag("show_breaks")}
              .crediting=${this._data.crediting}
              .today=${this._data.today}
              @az-changed=${this._changed}
              @az-done=${(t) => this._closeSession(t, e.id)}
            ></arbeitszeit-session-editor>` : O}`;
	}
	_renderDetail(e) {
		return E`<div
      class="detail"
      data-detail=${e.date}
      @input=${this._typed}
      @change=${this._typed}
    >
      ${e.carried.map((e) => E`<p class="meta" data-carried>
            ${P(e.hours)} h vom Einsatz am ${L(e.date)},
            ${e.start_time} Uhr
          </p>`)}
      ${this._gone ? E`<p class="warn" role="alert" data-gone>
              Diese Sitzung wurde inzwischen gelöscht oder verschoben.
            </p>` : O}
      ${xt(e.sessions, (e) => e.id, (e) => this._renderSession(e))}
      <arbeitszeit-day-entry
        .hass=${this.hass}
        .day=${e}
        @az-done=${this._changed}
      ></arbeitszeit-day-entry>
    </div>`;
	}
	view(e) {
		let t = Dt(e.days.flatMap((e) => e.blocks)), n = this._flag("show_breaks");
		return E`<div class="az">
      ${this._renderNav(e)} ${this._renderTotals(e)}
      ${this._renderAxis(t)}
      ${xt(e.days, (e) => e.date, (r) => E`${Vt(r, e, t, this._openDay === r.date, n, () => this._toggleDay(r.date))}
          ${this._openDay === r.date ? this._renderDetail(r) : O}`)}
      <div class="legend">
        <span><span class="key work" aria-hidden="true"></span> Arbeit</span>
        <span
          ><span class="key einsatz" aria-hidden="true"></span> Einsatz</span
        >
        <span class="status" role="status">${this._message}</span>
      </div>
    </div>`;
	}
	static styles = [Z, Ut];
}, Kt = class extends $ {
	static properties = {
		...$.properties,
		narrow: {
			type: Boolean,
			reflect: !0
		}
	};
	defaultTitle = "Arbeitszeit";
	constructor() {
		super(), this.narrow = !1, this._config = { type: "panel" };
	}
	body() {
		throw Error("the panel renders itself");
	}
	_answer(e, t) {
		return this._act(() => this.hass.callWS({
			type: "arbeitszeit/answer_break",
			break_id: e.id,
			deduct: t
		}));
	}
	_renderQuestions(e) {
		return e.pending_breaks.length ? E`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${e.pending_breaks.map((e) => E`<div class="line" data-break=${e.id}>
            <span
              >Pause ${I(e.date)} ${e.start_time}–${e.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${W("deduct", "Ja, abziehen", () => this._answer(e, !0), "primary")}
              ${W("keep", "Nein, war Arbeit", () => this._answer(e, !1))}
            </span>
          </div>`)}
    </section>` : O;
	}
	render() {
		let e = this._data;
		return E`
      <div class="topbar">
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button>
        <h1>Arbeitszeit</h1>
      </div>
      <main>
        ${this._renderError(this._error)}
        ${this._renderError(this._actionError)}
        ${e ? E`<section class="box current">
                  <arbeitszeit-status-bar
                    .hass=${this.hass}
                    .current=${e}
                    .reload=${this._reload}
                    .lock=${this._barLock}
                  ></arbeitszeit-status-bar>
                </section>
                ${this._renderQuestions(e)}
                <section class="box">${this.view(e)}</section>` : this._error ? O : E`<p class="meta">Lädt …</p>`}
      </main>
    `;
	}
	static styles = [
		...$.styles,
		lt,
		o`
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
    `
	];
}, qt = {
	arbeit: "Arbeit",
	pc_aktiv: "PC aktiv",
	unbekannt: "Unbekannt",
	keine_arbeit: "Keine Arbeit"
}, Jt = {
	at_desk: "Am Schreibtisch",
	laptop_online: "Laptop online",
	laptop_in_use: "Laptop in Benutzung",
	pc_active: "PC aktiv",
	start_ok: "Start erlaubt"
};
function Yt(e) {
	return e === !0 ? "Ja" : e === !1 ? "Nein" : "Unbekannt";
}
var Xt = class extends Q {
	defaultTitle = "Erkennung";
	message() {
		return { type: "arbeitszeit/detection" };
	}
	body(e) {
		return E`
      <div class="verdict" data-verdict>
        ${qt[e.verdict] ?? e.verdict}
      </div>
      ${e.reasons.length ? E`<ul class="reasons">
              ${e.reasons.map((e) => E`<li>${e}</li>`)}
            </ul>` : O}
      ${this._flag("show_signals") ? E`<div class="signals">
                ${Object.entries(Jt).map(([t, n]) => E`<div data-signal=${t}>
                      <span class="meta">${n}</span>
                      <strong>${Yt(e.signals[t])}</strong>
                    </div>`)}
              </div>
              ${e.power_w === null ? O : E`<p class="meta">
                      Leistung ${e.power_w}
                      W${e.baseline_w === null ? O : E` (Grundlast ${e.baseline_w} W)`}
                    </p>`}` : O}
    `;
	}
	static styles = [Z, o`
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
    `];
}, Zt = class extends N {
	static properties = { _config: { state: !0 } };
	switches = {};
	setConfig(e) {
		this._config = { ...e };
	}
	_emit(e) {
		this._config = e, this.dispatchEvent(new CustomEvent("config-changed", {
			detail: { config: e },
			bubbles: !0,
			composed: !0
		}));
	}
	_title(e) {
		let t = { ...this._config };
		e === "" ? delete t.title : t.title = e, this._emit(t);
	}
	_switch(e, t) {
		this._emit({
			...this._config,
			[e]: t
		});
	}
	render() {
		let e = this._config;
		return e ? E`<div class="editor">
      <label class="row"
        >Titel
        <input
          type="text"
          data-field="title"
          .value=${typeof e.title == "string" ? e.title : ""}
          @input=${(e) => this._title(e.target.value)}
      /></label>
      ${Object.entries(this.switches).map(([t, n]) => E`<label class="row check"
            ><input
              type="checkbox"
              data-field=${t}
              .checked=${e[t] !== !1}
              @change=${(e) => this._switch(t, e.target.checked)}
            />
            ${n}</label
          >`)}
    </div>` : E``;
	}
	static styles = o`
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
  `;
};
function Qt(e) {
	return class extends Zt {
		switches = e;
	};
}
// src/cards/sessions.ts
var $t = class extends $ {
	defaultTitle = "Sitzungen";
	body(e) {
		return this.view(e);
	}
	static styles = [...$.styles, o`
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
    `];
}, en = class extends Q {
	defaultTitle = "Arbeitszeit";
	opensPanel = !0;
	keepsData = !0;
	message() {
		return { type: "arbeitszeit/summary" };
	}
	_period(e, t, n) {
		return E`<div class="tile" data-tile=${e}>
      <small>${t}</small>
      <strong>${P(n.worked_h + n.credit_h)}</strong>
      <span class="meta"
        >Soll ${P(n.target_h)} · ${F(n.delta_h)}</span
      >
    </div>`;
	}
	_openLink() {
		return Ct(this.hass) ? this._link(E`<span class="meta">Arbeitszeit öffnen</span>`) : O;
	}
	body(e) {
		let t = E`
      <div class="tiles">
        ${this._flag("show_today") ? this._period("today", "Heute", e.today) : O}
        ${this._flag("show_week") ? this._period("week", "Woche", e.week) : O}
        ${this._flag("show_balance") ? E`<div class="tile" data-tile="balance">
                <small>Saldo</small>
                <strong>${F(e.balance_h)}</strong>
                <span class="meta"
                  >inkl. heute ${F(e.balance_incl_today_h)}</span
                >
              </div>` : O}
      </div>
    `;
		return E`<arbeitszeit-status-bar
        .hass=${this.hass}
        .current=${e}
        .reload=${this._reload}
        .lock=${this._barLock}
      ></arbeitszeit-status-bar>
      ${this._flag("show_today") || this._flag("show_week") || this._flag("show_balance") ? this._link(t) : this._openLink()}`;
	}
	static styles = [
		Z,
		lt,
		o`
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
    `
	];
}, tn = class extends Q {
	defaultTitle = "Woche";
	opensPanel = !0;
	message() {
		return { type: "arbeitszeit/week" };
	}
	_bar(e, t) {
		let n = (e) => `${Math.round(e / t * 100)}%`, r = this._flag("show_einsatz");
		return E`<div class="bar">
      <div class="target" data-target style="bottom:${n(e.target_h)}"></div>
      <div class="stack">
        ${r && e.einsatz_credit_h > 0 ? E`<div
                class="einsatz"
                data-einsatz
                style="height:${n(e.einsatz_credit_h)}"
              ></div>` : O}
        <div
          class="worked"
          data-worked
          style="height:${n(e.worked_h)}"
        ></div>
      </div>
    </div>`;
	}
	body(e) {
		let t = this._flag("show_einsatz"), n = (e) => e.worked_h + (t ? e.einsatz_credit_h : 0), r = Math.max(1, ...e.days.map((e) => Math.max(e.target_h, n(e))));
		return this._link(E`
      <div class="head">
        <span>${Re(e.week_start, e.week_end)}</span>
        <span class="meta"
          >Ist
          ${P(e.totals.worked_h + (t ? e.totals.credit_h : 0))}
          · Soll ${P(e.totals.target_h)}</span
        >
      </div>
      <div class="days">
        ${e.days.map((i) => E`<div
              class="day ${i.date === e.today ? "today" : ""}"
              data-day=${i.date}
            >
              ${this._bar(i, r)}
              <strong>${P(n(i))}</strong>
              ${t && i.einsatz_credit_h > 0 ? E`<small class="einsatz-text"
                      >+${P(i.einsatz_credit_h)} Einsatz</small
                    >` : O}
              <small
                >${Ie(ze(i.date))}
                ${I(i.date)}</small
              >
            </div>`)}
      </div>
    `);
	}
	static styles = [Z, o`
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
    `];
}, nn = [
	{
		tag: "arbeitszeit-summary",
		card: en,
		name: "Arbeitszeit: Übersicht",
		description: "Heute, Woche und Saldo auf einen Blick.",
		switches: {
			show_today: "Heute anzeigen",
			show_week: "Woche anzeigen",
			show_balance: "Saldo anzeigen"
		}
	},
	{
		tag: "arbeitszeit-week",
		card: tn,
		name: "Arbeitszeit: Woche",
		description: "Balken je Tag mit Soll-Linie und Einsatz-Anrechnung.",
		switches: { show_einsatz: "Einsatz-Anrechnung anzeigen" }
	},
	{
		tag: "arbeitszeit-sessions",
		card: $t,
		name: "Arbeitszeit: Sitzungen",
		description: "Sitzungen der Woche, bearbeiten und löschen.",
		switches: { show_breaks: "Pausen anzeigen" }
	},
	{
		tag: "arbeitszeit-detection",
		card: Xt,
		name: "Arbeitszeit: Erkennung",
		description: "Urteil, Gründe und Signale der Erkennung (aktualisiert sich alle 60 s).",
		switches: { show_signals: "Signale anzeigen" }
	}
], rn = window.customCards ??= [];
for (let e of nn) {
	let t = `${e.tag}-editor`;
	customElements.get(t) || customElements.define(t, Qt(e.switches)), customElements.get(e.tag) || (customElements.define(e.tag, class extends e.card {
		static getConfigElement() {
			return document.createElement(t);
		}
		static getStubConfig() {
			return { type: `custom:${e.tag}` };
		}
	}), rn.push({
		type: e.tag,
		name: e.name,
		description: e.description,
		preview: !1
	}));
}
// src/main.ts
customElements.get("arbeitszeit-panel") || customElements.define("arbeitszeit-panel", Kt);
