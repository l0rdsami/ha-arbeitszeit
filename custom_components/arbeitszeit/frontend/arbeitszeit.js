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
})(e) : e, { is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: ee, getOwnPropertySymbols: te, getPrototypeOf: ne } = Object, f = globalThis, re = f.trustedTypes, ie = re ? re.emptyScript : "", ae = f.reactiveElementPolyfillSupport, p = (e, t) => e, m = {
	toAttribute(e, t) {
		switch (t) {
			case Boolean:
				e = e ? ie : null;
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
}, oe = (e, t) => !l(e, t), se = {
	attribute: !0,
	type: String,
	converter: m,
	reflect: !1,
	useDefault: !1,
	hasChanged: oe
};
Symbol.metadata ??= Symbol("metadata"), f.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var h = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = se) {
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
		return this.elementProperties.get(e) ?? se;
	}
	static _$Ei() {
		if (this.hasOwnProperty(p("elementProperties"))) return;
		let e = ne(this);
		e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
	}
	static finalize() {
		if (this.hasOwnProperty(p("finalized"))) return;
		if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(p("properties"))) {
			let e = this.properties, t = [...ee(e), ...te(e)];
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
			let i = (n.converter?.toAttribute === void 0 ? m : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? m : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? oe)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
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
h.elementStyles = [], h.shadowRootOptions = { mode: "open" }, h[p("elementProperties")] = /* @__PURE__ */ new Map(), h[p("finalized")] = /* @__PURE__ */ new Map(), ae?.({ ReactiveElement: h }), (f.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var g = globalThis, _ = (e) => e, v = g.trustedTypes, y = v ? v.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, b = "$lit$", x = `lit$${Math.random().toFixed(9).slice(2)}$`, ce = "?" + x, le = `<${ce}>`, S = document, C = () => S.createComment(""), w = (e) => e === null || typeof e != "object" && typeof e != "function", T = Array.isArray, ue = (e) => T(e) || typeof e?.[Symbol.iterator] == "function", E = "[ 	\n\f\r]", D = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, de = /-->/g, O = />/g, k = RegExp(`>|${E}(?:([^\\s"'>=/]+)(${E}*=${E}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), A = /'/g, fe = /"/g, pe = /^(?:script|style|textarea|title)$/i, j = ((e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}))(1), M = Symbol.for("lit-noChange"), N = Symbol.for("lit-nothing"), me = /* @__PURE__ */ new WeakMap(), P = S.createTreeWalker(S, 129);
function F(e, t) {
	if (!T(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return y === void 0 ? t : y.createHTML(t);
}
var he = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = D;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === D ? c[1] === "!--" ? o = de : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = k) : (pe.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = k) : o = O : o === k ? c[0] === ">" ? (o = i ?? D, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? k : c[3] === "\"" ? fe : A) : o === fe || o === A ? o = k : o === de || o === O ? o = D : (o = k, i = void 0);
		let d = o === k && e[t + 1].startsWith("/>") ? " " : "";
		a += o === D ? n + le : l >= 0 ? (r.push(s), n.slice(0, l) + b + n.slice(l) + x + d) : n + x + (l === -2 ? t : d);
	}
	return [F(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, I = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = he(t, n);
		if (this.el = e.createElement(l, r), P.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = P.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(b)) {
					let t = u[o++], n = i.getAttribute(e).split(x), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? _e : r[1] === "?" ? ve : r[1] === "@" ? ye : z
					}), i.removeAttribute(e);
				} else e.startsWith(x) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (pe.test(i.tagName)) {
					let e = i.textContent.split(x), t = e.length - 1;
					if (t > 0) {
						i.textContent = v ? v.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], C()), P.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], C());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === ce) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(x, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += x.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = S.createElement("template");
		return n.innerHTML = e, n;
	}
};
function L(e, t, n = e, r) {
	if (t === M) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = w(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = L(e, i._$AS(e, t.values), i, r)), t;
}
var ge = class {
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
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? S).importNode(t, !0);
		P.currentNode = r;
		let i = P.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new R(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new be(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = P.nextNode(), a++);
		}
		return P.currentNode = S, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, R = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = N, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
		e = L(this, e, t), w(e) ? e === N || e == null || e === "" ? (this._$AH !== N && this._$AR(), this._$AH = N) : e !== this._$AH && e !== M && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? ue(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== N && w(this._$AH) ? this._$AA.nextSibling.data = e : this.T(S.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = I.createElement(F(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new ge(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = me.get(e.strings);
		return t === void 0 && me.set(e.strings, t = new I(e)), t;
	}
	k(t) {
		T(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(C()), this.O(C()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = _(e).nextSibling;
			_(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, z = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = N, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = N;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = L(this, e, t, 0), a = !w(e) || e !== this._$AH && e !== M, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = L(this, r[n + o], t, o), s === M && (s = this._$AH[o]), a ||= !w(s) || s !== this._$AH[o], s === N ? e = N : e !== N && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === N ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, _e = class extends z {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === N ? void 0 : e;
	}
}, ve = class extends z {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== N);
	}
}, ye = class extends z {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = L(this, e, t, 0) ?? N) === M) return;
		let n = this._$AH, r = e === N && n !== N || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== N && (n === N || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, be = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		L(this, e);
	}
};
(0, g.litHtmlPolyfillSupport)?.(I, R), (g.litHtmlVersions ??= []).push("3.3.3");
var xe = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new R(t.insertBefore(C(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, B = globalThis, V = class extends h {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = xe(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return M;
	}
};
V._$litElement$ = !0, V.finalized = !0, B.litElementHydrateSupport?.({ LitElement: V }), (0, B.litElementPolyfillSupport)?.({ LitElement: V }), (B.litElementVersions ??= []).push("4.2.2");
// src/logic/edit.ts
var Se = /^([01]?\d|2[0-3]):[0-5]\d$/;
function H(e) {
	return Se.test(e);
}
function Ce(e) {
	return e.length === 4 ? `0${e}` : e;
}
function we(e, t) {
	let n = { session_id: e.id }, r = Ce(t.start), i = Ce(t.end);
	return r !== e.start_time && (n.start = `${e.date} ${r}:00`), i !== "" && i !== e.end_time && (n.end = `${e.date} ${i}:00`), t.note !== e.note && (n.note = t.note), Object.keys(n).length > 1 ? n : null;
}
function U(e) {
	if (typeof e == "string" && e) return e;
	if (e instanceof Error && e.message) return e.message;
	if (typeof e == "object" && e) {
		let t = e.message;
		if (typeof t == "string" && t) return t;
	}
	return "Unbekannter Fehler";
}
function Te(e, t) {
	if (typeof e == "object" && e && t) {
		let n = e;
		if (typeof n.translation_key == "string") {
			let e = typeof n.translation_domain == "string" ? n.translation_domain : "arbeitszeit", r = typeof n.translation_placeholders == "object" && n.translation_placeholders !== null ? Object.entries(n.translation_placeholders).flatMap(([e, t]) => [e, String(t)]) : [], i = t(`component.${e}.exceptions.${n.translation_key}.message`, ...r);
			if (i) return i;
		}
	}
	return U(e);
}
// src/logic/format.ts
var Ee = [
	"Mo",
	"Di",
	"Mi",
	"Do",
	"Fr",
	"Sa",
	"So"
], De = (e) => String(e).padStart(2, "0");
function W(e) {
	return Math.round(e * 60);
}
function G(e) {
	let t = Math.abs(W(e)), n = `${Math.floor(t / 60)}:${De(t % 60)}`;
	return W(e) < 0 ? `−${n}` : n;
}
function K(e) {
	let t = W(e);
	return t === 0 ? "±0:00" : `${t > 0 ? "+" : ""}${G(e)}`;
}
function q(e) {
	return Ee[e] ?? "";
}
function J(e) {
	let [, t, n] = e.split("-");
	return `${n}.${t}.`;
}
function Oe(e) {
	let [t, n, r] = e.split("-").map(Number), i = new Date(Date.UTC(t, n - 1, r)), a = i.getUTCDay() || 7;
	i.setUTCDate(i.getUTCDate() + 4 - a);
	let o = Date.UTC(i.getUTCFullYear(), 0, 1);
	return Math.ceil(((i.getTime() - o) / 864e5 + 1) / 7);
}
function Y(e, t) {
	return `KW ${Oe(e)} · ${J(e)}–${J(t)}${t.slice(0, 4)}`;
}
function X(e) {
	let [t, n, r] = e.split("-").map(Number);
	return (new Date(Date.UTC(t, n - 1, r)).getUTCDay() + 6) % 7;
}
function ke(e, t) {
	let [n, r] = new Intl.DateTimeFormat("sv-SE", {
		timeZone: t,
		year: "numeric",
		month: "2-digit",
		day: "2-digit",
		hour: "2-digit",
		minute: "2-digit",
		hourCycle: "h23"
	}).format(new Date(e)).split(" ");
	return {
		date: n,
		time: r
	};
}
// src/logic/week.ts
function Z(e, t) {
	let [n, r, i] = e.split("-").map(Number);
	return new Date(Date.UTC(n, r - 1, i + 7 * t)).toISOString().slice(0, 10);
}
function Ae(e, t) {
	return t >= e && t < Z(e, 1);
}
// src/panel.ts
var je = {
	sitzung_nachtragen: "Sitzung nachtragen",
	sitzung_korrigieren: "Sitzung korrigieren",
	abwesenheit_eintragen: "Urlaub / Krank",
	gebuchte_stunden: "Gebuchte Stunden",
	saldo_korrektur: "Saldo-Korrektur",
	einsatz_bearbeiten: "Einsatz bearbeiten",
	erkennung_korrigieren: "Erkennung korrigieren"
}, Me = 6e4, Ne = {
	work: "Arbeit",
	einsatz: "Einsatz"
}, Pe = {
	urlaub: "Urlaub",
	krank: "Krank",
	gleittag: "Gleittag",
	sonstiges: "Sonstiges",
	buerotag: "Bürotag"
}, Fe = class extends V {
	static properties = {
		hass: { attribute: !1 },
		narrow: {
			type: Boolean,
			reflect: !0
		},
		_week: { state: !0 },
		_loadError: { state: !0 },
		_editing: { state: !0 },
		_editError: { state: !0 },
		_confirmDelete: { state: !0 },
		_actionError: { state: !0 }
	};
	_weekStart;
	_loaded = !1;
	_timer;
	constructor() {
		super(), this.narrow = !1;
	}
	connectedCallback() {
		super.connectedCallback(), this._timer = setInterval(() => {
			this._editing || this._load();
		}, Me);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), clearInterval(this._timer);
	}
	willUpdate(e) {
		e.has("hass") && this.hass && !this._loaded && (this._loaded = !0, this._load());
	}
	async _load() {
		if (this.hass) try {
			let e = { type: "arbeitszeit/week" };
			this._weekStart && (e.week_start = this._weekStart), this._week = await this.hass.callWS(e), this._loadError = void 0;
		} catch (e) {
			this._loadError = U(e);
		}
	}
	async _go(e) {
		this._week && (this._weekStart = e === "today" ? void 0 : Z(this._week.week_start, e), this._editing = void 0, this._confirmDelete = void 0, await this._load());
	}
	async _act(e) {
		this._actionError = void 0;
		try {
			await e();
		} catch (e) {
			return this._actionError = U(e), !1;
		}
		return await this._load(), !0;
	}
	_service(e, t) {
		return this.hass.callService("arbeitszeit", e, t);
	}
	_startEdit(e) {
		this._editing = {
			id: e.id,
			start: e.start_time,
			end: e.end_time ?? "",
			note: e.note
		}, this._editError = void 0, this._confirmDelete = void 0;
	}
	_setField(e, t) {
		this._editing &&= {
			...this._editing,
			[e]: t
		};
	}
	async _save(e) {
		let t = this._editing;
		if (!t) return;
		if (!H(t.start) || t.end !== "" && !H(t.end)) {
			this._editError = "Bitte die Uhrzeit als HH:MM eingeben.";
			return;
		}
		if (t.end === "" && !e.running) {
			this._editError = "Bitte ein Ende eingeben.";
			return;
		}
		let n = we(e, t);
		if (!n) this._editError = "Nichts geändert.";
		else {
			this._editError = void 0;
			try {
				await this._service("edit_session", n);
			} catch (e) {
				this._editError = U(e);
				return;
			}
			this._editing = void 0, await this._load();
		}
	}
	async _delete(e) {
		this._confirmDelete = void 0, await this._act(() => this._service("delete_session", { session_id: e.id }));
	}
	_review(e, t) {
		return this._act(() => this._service("review_shadow", {
			session_id: e.id,
			decision: t
		}));
	}
	_answerBreak(e, t) {
		return this._act(() => this.hass.callWS({
			type: "arbeitszeit/answer_break",
			break_id: e.id,
			deduct: t
		}));
	}
	_openForm(e) {
		this.dispatchEvent(new CustomEvent("hass-more-info", {
			detail: { entityId: e },
			bubbles: !0,
			composed: !0
		}));
	}
	_renderError(e) {
		return e ? j`<div class="error" data-error role="alert">${e}</div>` : N;
	}
	_renderSession(e) {
		let t = this._editing?.id === e.id ? this._editing : void 0;
		if (t) return j`<li class="session editing" data-session=${e.id}>
        <div class="fields">
          <label
            >Beginn
            <input
              type="time"
              data-field="start"
              .value=${t.start}
              @input=${(e) => this._setField("start", e.target.value)}
          /></label>
          <label
            >Ende
            <input
              type="time"
              data-field="end"
              .value=${t.end}
              @input=${(e) => this._setField("end", e.target.value)}
          /></label>
          <label class="note"
            >Notiz
            <input
              type="text"
              data-field="note"
              .value=${t.note}
              @input=${(e) => this._setField("note", e.target.value)}
          /></label>
        </div>
        ${this._renderError(this._editError)}
        <div class="buttons">
          <button
            data-action="save"
            class="primary"
            @click=${() => this._save(e)}
          >
            Speichern
          </button>
          <button
            data-action="cancel"
            @click=${() => {
			this._editing = void 0, this._editError = void 0;
		}}
          >
            Abbrechen
          </button>
        </div>
      </li>`;
		let n = this._confirmDelete === e.id;
		return j`<li class="session" data-session=${e.id}>
      <span class="times">
        ${e.start_time}–${e.end_time ?? "läuft"}
      </span>
      <span class="kind ${e.kind}">${Ne[e.kind]}</span>
      ${e.note ? j`<span class="note-text">${e.note}</span>` : N}
      ${e.breaks.map((e) => j`<span class="break"
            >Pause ${e.start_time}–${e.end_time}
            ${e.status === "deducted" ? "(abgezogen)" : ""}</span
          >`)}
      <span class="buttons">
        ${n ? j`<button
                  data-action="confirm-delete"
                  class="danger"
                  @click=${() => this._delete(e)}
                >
                  Wirklich löschen
                </button>
                <button
                  data-action="cancel-delete"
                  @click=${() => this._confirmDelete = void 0}
                >
                  Nein
                </button>` : j`<button
                  data-action="edit"
                  @click=${() => this._startEdit(e)}
                >
                  Bearbeiten
                </button>
                <button
                  data-action="delete"
                  @click=${() => {
			this._confirmDelete = e.id, this._editing = void 0;
		}}
                >
                  Löschen
                </button>`}
      </span>
    </li>`;
	}
	_renderDay(e, t) {
		let n = X(e.date), r = e.worked_h + e.einsatz_credit_h, i = e.target_h > 0 ? Math.min(r / e.target_h, 1) : +(r > 0);
		return j`<section
      class="day ${e.date === t ? "today" : ""}"
      data-day=${e.date}
    >
      <header>
        <strong>${q(n)} ${J(e.date)}</strong>
        ${e.absence ? j`<span class="badge"
                >${Pe[e.absence] ?? e.absence}</span
              >` : N}
        <span class="figures">
          Ist ${G(r)} · Soll ${G(e.target_h)}
          ${e.target_h > 0 || r > 0 ? j`· ${K(r - e.target_h)}` : N}
        </span>
      </header>
      <div class="bar">
        <div style="width:${Math.round(i * 100)}%"></div>
      </div>
      ${e.einsatz_credit_h > 0 ? j`<div class="meta">
              Einsatz angerechnet ${G(e.einsatz_credit_h)}
            </div>` : N}
      ${e.booked_h === null ? N : j`<div class="meta">
              Gebucht ${G(e.booked_h)}
              ${e.diff_h === null ? N : j`(${K(e.diff_h)})`}
            </div>`}
      ${e.sessions.length ? j`<ul>
              ${e.sessions.map((e) => this._renderSession(e))}
            </ul>` : N}
    </section>`;
	}
	_renderQuestions(e) {
		return !e.open_reviews.length && !e.pending_breaks.length ? N : j`<section class="questions">
      <h2>Offene Fragen</h2>
      ${e.open_reviews.map((t) => j`<div class="question" data-review=${t.id}>
            <span>${t.text}</span>
            <span class="buttons">
              <button
                class="primary"
                data-action="confirm"
                @click=${() => this._review(t, "confirm")}
              >
                Stimmt
              </button>
              <button
                data-action="reject"
                @click=${() => this._review(t, "reject")}
              >
                Stimmt nicht
              </button>
              ${e.forms.erkennung_korrigieren ? j`<button
                      data-action="correct"
                      @click=${() => this._openForm(e.forms.erkennung_korrigieren)}
                    >
                      Korrigieren
                    </button>` : N}
            </span>
          </div>`)}
      ${e.pending_breaks.map((e) => j`<div class="question" data-break=${e.id}>
            <span>
              Pause ${J(e.date)} ${e.start_time}–${e.end_time} abziehen?
            </span>
            <span class="buttons">
              <button
                class="primary"
                data-action="deduct"
                @click=${() => this._answerBreak(e, !0)}
              >
                Ja, abziehen
              </button>
              <button
                data-action="keep"
                @click=${() => this._answerBreak(e, !1)}
              >
                Nein, war Arbeit
              </button>
            </span>
          </div>`)}
    </section>`;
	}
	_renderForms(e) {
		let t = Object.keys(je).filter((t) => e.forms[t] && t !== "erkennung_korrigieren");
		return j`<section class="forms">
      <h2>Formulare</h2>
      ${t.length ? j`<div class="buttons">
              ${t.map((t) => j`<button
                    data-form=${t}
                    @click=${() => this._openForm(e.forms[t])}
                  >
                    ${je[t]}
                  </button>`)}
            </div>` : j`<p class="meta">
              Noch keine Formular-Skripte angelegt (Blueprints „Arbeitszeit:
              …“).
            </p>`}
    </section>`;
	}
	render() {
		let e = this._week;
		return j`
      <div class="topbar">
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button>
        <h1>Arbeitszeit</h1>
      </div>
      <main>
        ${this._renderError(this._loadError)}
        ${this._renderError(this._actionError)}
        ${e ? j`
                <nav class="weeknav">
                  <button
                    data-action="prev-week"
                    @click=${() => this._go(-1)}
                    aria-label="Vorige Woche"
                  >
                    ‹
                  </button>
                  <span class="label"
                    >${Y(e.week_start, e.week_end)}</span
                  >
                  <button
                    data-action="next-week"
                    @click=${() => this._go(1)}
                    aria-label="Nächste Woche"
                  >
                    ›
                  </button>
                  ${Ae(e.week_start, e.today) ? N : j`<button
                          data-action="this-week"
                          @click=${() => this._go("today")}
                        >
                          Heute
                        </button>`}
                </nav>
                <div class="totals">
                  <div>
                    <small>Ist</small
                    >${G(e.totals.worked_h + e.totals.credit_h)}
                  </div>
                  <div>
                    <small>Soll</small>${G(e.totals.target_h)}
                  </div>
                  <div>
                    <small>Differenz</small>${K(e.totals.delta_h)}
                  </div>
                </div>
                ${this._renderQuestions(e)}
                ${e.days.map((t) => this._renderDay(t, e.today))}
                ${this._renderForms(e)}
              ` : this._loadError ? N : j`<p class="meta">Lädt …</p>`}
      </main>
    `;
	}
	static styles = o`
    :host {
      display: block;
      min-height: 100%;
      background: var(--primary-background-color);
      color: var(--primary-text-color);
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
      max-width: 900px;
      margin: 0 auto;
      padding: 16px;
      box-sizing: border-box;
    }
    :host([narrow]) main {
      padding: 8px;
    }
    .weeknav {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 12px;
    }
    .weeknav .label {
      flex: 1;
      text-align: center;
      font-weight: 500;
    }
    .totals {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      margin-bottom: 12px;
      text-align: center;
      font-size: 20px;
    }
    .totals small {
      display: block;
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .day,
    .questions,
    .forms {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
      padding: 12px;
      margin-bottom: 12px;
    }
    .day.today {
      outline: 2px solid var(--primary-color);
    }
    .day header {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 8px;
    }
    .figures {
      margin-left: auto;
      color: var(--secondary-text-color);
    }
    .badge {
      background: var(--secondary-background-color);
      border-radius: 8px;
      padding: 0 8px;
      font-size: 12px;
    }
    .bar {
      height: 6px;
      border-radius: 3px;
      background: var(--divider-color);
      margin: 8px 0;
    }
    .bar div {
      height: 100%;
      border-radius: 3px;
      background: var(--primary-color);
    }
    .meta {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    ul {
      list-style: none;
      margin: 8px 0 0;
      padding: 0;
    }
    .session {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      padding: 6px 0;
      border-top: 1px solid var(--divider-color);
    }
    .session.editing {
      flex-direction: column;
      align-items: stretch;
    }
    .times {
      font-variant-numeric: tabular-nums;
      font-weight: 500;
    }
    .kind.einsatz {
      color: var(--warning-color, #ff9800);
    }
    .break,
    .note-text {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-left: auto;
    }
    .fields {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .fields label {
      display: flex;
      flex-direction: column;
      font-size: 12px;
      color: var(--secondary-text-color);
    }
    .fields .note {
      flex: 1;
      min-width: 160px;
    }
    input {
      font: inherit;
      padding: 8px;
      min-height: 20px;
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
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
    .error {
      background: var(--error-color, #db4437);
      color: #fff;
      border-radius: 8px;
      padding: 8px 12px;
      margin: 8px 0;
    }
    .question {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      padding: 6px 0;
    }
    :host([narrow]) .buttons {
      width: 100%;
      margin-left: 0;
    }
    :host([narrow]) .buttons button {
      flex: 1;
    }
    :host([narrow]) .figures {
      margin-left: 0;
      width: 100%;
    }
  `;
}, Ie = 6e4, Q = o`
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
`, $ = class extends V {
	static properties = {
		hass: { attribute: !1 },
		_config: { state: !0 },
		_data: { state: !0 },
		_error: { state: !0 },
		_actionError: { state: !0 }
	};
	_localize;
	_timer;
	_started = !1;
	busy() {
		return !1;
	}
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
		super.connectedCallback(), this._timer = setInterval(() => {
			this.busy() || this._load();
		}, Ie);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), clearInterval(this._timer);
	}
	willUpdate(e) {
		e.has("hass") && this.hass && !this._started && this._load();
	}
	async _load() {
		if (this.hass && this._config) {
			if (!this._started) try {
				this._localize = await this.hass.loadBackendTranslation?.("exceptions", "arbeitszeit") ?? void 0;
			} catch {}
			this._started = !0;
			try {
				this._data = await this.hass.callWS(this.message()), this._error = void 0;
			} catch (e) {
				this._error = U(e);
			}
		}
	}
	_errorText(e) {
		return Te(e, this._localize ?? this.hass?.localize);
	}
	async _act(e) {
		this._actionError = void 0;
		try {
			await e();
		} catch (e) {
			return this._actionError = this._errorText(e), !1;
		}
		return await this._load(), !0;
	}
	_service(e, t) {
		return this.hass.callService("arbeitszeit", e, t);
	}
	_flag(e, t = !0) {
		let n = this._config?.[e];
		return typeof n == "boolean" ? n : t;
	}
	_renderError(e) {
		return e ? j`<div class="error" data-error role="alert">${e}</div>` : N;
	}
	render() {
		let e = this._config?.title ?? this.defaultTitle, t;
		return t = this._error ? j`<div class="unavailable" data-unavailable>
        ${this._error}
      </div>` : this.hass ? this._data ? j`${this._renderError(this._actionError)}${this.body(this._data)}` : j`<p class="meta">Lädt …</p>` : j`<div class="unavailable" data-unavailable>
        Warte auf Home Assistant …
      </div>`, j`<div class="card">
      ${e ? j`<h2 class="title">${e}</h2>` : N}${t}
    </div>`;
	}
	static styles = Q;
}, Le = {
	arbeit: "Arbeit",
	pc_aktiv: "PC aktiv",
	unbekannt: "Unbekannt",
	keine_arbeit: "Keine Arbeit"
}, Re = {
	at_desk: "Am Schreibtisch",
	laptop_online: "Laptop online",
	laptop_in_use: "Laptop in Benutzung",
	pc_active: "PC aktiv",
	start_ok: "Start erlaubt"
};
function ze(e) {
	return e === !0 ? "Ja" : e === !1 ? "Nein" : "Unbekannt";
}
var Be = class extends $ {
	defaultTitle = "Erkennung";
	message() {
		return { type: "arbeitszeit/detection" };
	}
	body(e) {
		return j`
      <div class="verdict" data-verdict>
        ${Le[e.verdict] ?? e.verdict}
        <span class="meta"
          >${e.mode === "shadow" ? "Schattenmodus" : "Live"}</span
        >
      </div>
      ${e.reasons.length ? j`<ul class="reasons">
              ${e.reasons.map((e) => j`<li>${e}</li>`)}
            </ul>` : N}
      ${this._flag("show_signals") ? j`<div class="signals">
                ${Object.entries(Re).map(([t, n]) => j`<div data-signal=${t}>
                      <span class="meta">${n}</span>
                      <strong>${ze(e.signals[t])}</strong>
                    </div>`)}
              </div>
              ${e.power_w === null ? N : j`<p class="meta">
                      Leistung ${e.power_w}
                      W${e.baseline_w === null ? N : j` (Grundlast ${e.baseline_w} W)`}
                    </p>`}` : N}
    `;
	}
	static styles = [Q, o`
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
}, Ve = class extends V {
	static properties = {
		hass: { attribute: !1 },
		_config: { state: !0 }
	};
	switches = [];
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
		return e ? j`<div class="editor">
      <label class="row"
        >Titel
        <input
          type="text"
          data-field="title"
          .value=${typeof e.title == "string" ? e.title : ""}
          @input=${(e) => this._title(e.target.value)}
      /></label>
      ${this.switches.map((t) => {
			let n = e[t.name], r = typeof n == "boolean" ? n : t.fallback;
			return j`<label class="row check"
          ><input
            type="checkbox"
            data-field=${t.name}
            .checked=${r}
            @change=${(e) => this._switch(t.name, e.target.checked)}
          />
          ${t.label}</label
        >`;
		})}
    </div>` : j``;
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
function He(e) {
	return class extends Ve {
		switches = e;
	};
}
// src/cards/reviews.ts
var Ue = class extends $ {
	static properties = {
		...$.properties,
		_correcting: { state: !0 },
		_correctError: { state: !0 }
	};
	defaultTitle = "Offene Fragen";
	message() {
		return { type: "arbeitszeit/week" };
	}
	_hidden() {
		return !!this._data && !this._error && !this._data.open_reviews.length && !this._data.pending_breaks.length && this._flag("hide_when_empty", !1);
	}
	render() {
		return this._hidden() ? N : super.render();
	}
	updated() {
		this.toggleAttribute("hidden", this._hidden());
	}
	_review(e, t) {
		return this._act(() => this._service("review_shadow", {
			session_id: e.id,
			decision: t
		}));
	}
	busy() {
		return !!this._correcting;
	}
	_startCorrection(e) {
		let t = this.hass?.config?.time_zone, n = ke(e.start, t), r = e.end ? ke(e.end, t) : void 0;
		this._correcting = {
			id: e.id,
			startDate: n.date,
			endDate: r?.date ?? n.date,
			start: n.time,
			end: r?.time ?? ""
		}, this._correctError = void 0;
	}
	_setCorrection(e, t) {
		this._correcting &&= {
			...this._correcting,
			[e]: t
		};
	}
	async _saveCorrection() {
		let e = this._correcting;
		if (!e) return;
		if (!H(e.start) || !H(e.end)) {
			this._correctError = "Bitte die Uhrzeit als HH:MM eingeben.";
			return;
		}
		let t = (e) => e.length === 4 ? `0${e}` : e;
		this._correctError = void 0;
		try {
			await this._service("review_shadow", {
				session_id: e.id,
				decision: "correct",
				start: `${e.startDate} ${t(e.start)}:00`,
				end: `${e.endDate} ${t(e.end)}:00`
			});
		} catch (e) {
			this._correctError = this._errorText(e);
			return;
		}
		this._correcting = void 0, await this._load();
	}
	_renderCorrection(e) {
		let t = (e, t, n) => j`<label
        >${t}
        <input
          type="time"
          data-field=${e}
          .value=${n}
          @input=${(t) => this._setCorrection(e, t.target.value)}
      /></label>`;
		return j`<div class="fields">
        ${t("start", "Beginn", e.start)} ${t("end", "Ende", e.end)}
      </div>
      ${this._renderError(this._correctError)}
      <span class="buttons">
        <button
          class="primary"
          data-action="save-correction"
          @click=${() => this._saveCorrection()}
        >
          Speichern
        </button>
        <button
          data-action="cancel-correction"
          @click=${() => this._correcting = void 0}
        >
          Abbrechen
        </button>
      </span>`;
	}
	_answerBreak(e, t) {
		return this._act(() => this.hass.callWS({
			type: "arbeitszeit/answer_break",
			break_id: e.id,
			deduct: t
		}));
	}
	body(e) {
		return !e.open_reviews.length && !e.pending_breaks.length ? j`<p class="meta">Keine offenen Fragen.</p>` : j`
      ${e.open_reviews.map((e) => j`<div class="question" data-review=${e.id}>
            <span>${e.text}</span>
            ${this._correcting?.id === e.id ? this._renderCorrection(this._correcting) : j`<span class="buttons">
                    <button
                      class="primary"
                      data-action="confirm"
                      @click=${() => this._review(e, "confirm")}
                    >
                      Stimmt
                    </button>
                    <button
                      data-action="reject"
                      @click=${() => this._review(e, "reject")}
                    >
                      Stimmt nicht
                    </button>
                    <button
                      data-action="correct"
                      @click=${() => this._startCorrection(e)}
                    >
                      Korrigieren
                    </button>
                  </span>`}
          </div>`)}
      ${e.pending_breaks.map((e) => j`<div class="question" data-break=${e.id}>
            <span
              >Pause ${J(e.date)} ${e.start_time}–${e.end_time}
              abziehen?</span
            >
            <span class="buttons">
              <button
                class="primary"
                data-action="deduct"
                @click=${() => this._answerBreak(e, !0)}
              >
                Ja, abziehen
              </button>
              <button
                data-action="keep"
                @click=${() => this._answerBreak(e, !1)}
              >
                Nein, war Arbeit
              </button>
            </span>
          </div>`)}
    `;
	}
	static styles = [Q, o`
      .fields {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      .fields label {
        display: flex;
        flex-direction: column;
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .question {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 6px 0;
      }
    `];
}, We = {
	work: "Arbeit",
	einsatz: "Einsatz"
}, Ge = class extends $ {
	static properties = {
		...$.properties,
		_editing: { state: !0 },
		_editError: { state: !0 },
		_confirmDelete: { state: !0 }
	};
	_weekStart;
	defaultTitle = "Sitzungen";
	message() {
		let e = { type: "arbeitszeit/week" };
		return this._weekStart && (e.week_start = this._weekStart), e;
	}
	busy() {
		return !!this._editing;
	}
	async _go(e) {
		this._data && (this._weekStart = e === "today" ? void 0 : Z(this._data.week_start, e), this._editing = void 0, this._confirmDelete = void 0, await this._load());
	}
	_startEdit(e) {
		this._editing = {
			id: e.id,
			start: e.start_time,
			end: e.end_time ?? "",
			note: e.note
		}, this._editError = void 0, this._confirmDelete = void 0;
	}
	_setField(e, t) {
		this._editing &&= {
			...this._editing,
			[e]: t
		};
	}
	async _save(e) {
		let t = this._editing;
		if (!t) return;
		if (!H(t.start) || t.end !== "" && !H(t.end)) {
			this._editError = "Bitte die Uhrzeit als HH:MM eingeben.";
			return;
		}
		if (t.end === "" && !e.running) {
			this._editError = "Bitte ein Ende eingeben.";
			return;
		}
		let n = we(e, t);
		if (!n) this._editError = "Nichts geändert.";
		else {
			this._editError = void 0;
			try {
				await this._service("edit_session", n);
			} catch (e) {
				this._editError = this._errorText(e);
				return;
			}
			this._editing = void 0, await this._load();
		}
	}
	async _delete(e) {
		this._confirmDelete = void 0, await this._act(() => this._service("delete_session", { session_id: e.id }));
	}
	_input(e, t, n, r) {
		return j`<label
      >${t}
      <input
        type=${r}
        data-field=${e}
        .value=${n}
        @input=${(t) => this._setField(e, t.target.value)}
    /></label>`;
	}
	_renderSession(e) {
		let t = this._editing?.id === e.id ? this._editing : void 0;
		if (t) return j`<li class="session editing" data-session=${e.id}>
        <div class="fields">
          ${this._input("start", "Beginn", t.start, "time")}
          ${this._input("end", "Ende", t.end, "time")}
          ${this._input("note", "Notiz", t.note, "text")}
        </div>
        ${this._renderError(this._editError)}
        <div class="buttons">
          <button
            class="primary"
            data-action="save"
            @click=${() => this._save(e)}
          >
            Speichern
          </button>
          <button
            data-action="cancel"
            @click=${() => {
			this._editing = void 0, this._editError = void 0;
		}}
          >
            Abbrechen
          </button>
        </div>
      </li>`;
		let n = this._confirmDelete === e.id;
		return j`<li class="session" data-session=${e.id}>
      <span class="times">${e.start_time}–${e.end_time ?? "läuft"}</span>
      <span class="kind ${e.kind}">${We[e.kind]}</span>
      ${e.note ? j`<span class="meta">${e.note}</span>` : N}
      ${this._flag("show_breaks") ? e.breaks.map((e) => j`<span class="meta"
                  >Pause
                  ${e.start_time}–${e.end_time}${e.status === "deducted" ? " (abgezogen)" : ""}</span
                >`) : N}
      <span class="buttons">
        ${n ? j`<button
                  class="danger"
                  data-action="confirm-delete"
                  @click=${() => this._delete(e)}
                >
                  Wirklich löschen
                </button>
                <button
                  data-action="cancel-delete"
                  @click=${() => this._confirmDelete = void 0}
                >
                  Nein
                </button>` : j`<button
                  data-action="edit"
                  @click=${() => this._startEdit(e)}
                >
                  Bearbeiten
                </button>
                <button
                  data-action="delete"
                  @click=${() => {
			this._confirmDelete = e.id, this._editing = void 0;
		}}
                >
                  Löschen
                </button>`}
      </span>
    </li>`;
	}
	body(e) {
		let t = e.days.filter((e) => e.sessions.length);
		return j`
      <nav class="weeknav">
        <button
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${() => this._go(-1)}
        >
          ‹
        </button>
        <span class="label">${Y(e.week_start, e.week_end)}</span>
        <button
          data-action="next-week"
          aria-label="Nächste Woche"
          @click=${() => this._go(1)}
        >
          ›
        </button>
        ${Ae(e.week_start, e.today) ? N : j`<button
                data-action="this-week"
                @click=${() => this._go("today")}
              >
                Heute
              </button>`}
      </nav>
      ${t.length ? t.map((e) => j`<section data-day=${e.date}>
                  <strong
                    >${q(X(e.date))}
                    ${J(e.date)}</strong
                  >
                  <ul>
                    ${e.sessions.map((e) => this._renderSession(e))}
                  </ul>
                </section>`) : j`<p class="meta">Keine Sitzungen in dieser Woche.</p>`}
    `;
	}
	static styles = [Q, o`
      .weeknav {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
      }
      .weeknav .label {
        flex: 1;
        text-align: center;
        font-weight: 500;
      }
      ul {
        list-style: none;
        margin: 4px 0 8px;
        padding: 0;
      }
      .session {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 6px 0;
        border-top: 1px solid var(--divider-color);
      }
      .session.editing {
        flex-direction: column;
        align-items: stretch;
      }
      .times {
        font-variant-numeric: tabular-nums;
        font-weight: 500;
      }
      .kind.einsatz {
        color: var(--warning-color, #ff9800);
      }
      .fields {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      .fields label {
        display: flex;
        flex-direction: column;
        font-size: 12px;
        color: var(--secondary-text-color);
      }
    `];
}, Ke = {
	inaktiv: "Inaktiv",
	arbeitet: "Arbeitet",
	weg: "Weg",
	nachfrage: "Nachfrage",
	einsatz: "Einsatz"
}, qe = class extends $ {
	defaultTitle = "Arbeitszeit";
	message() {
		return { type: "arbeitszeit/summary" };
	}
	_period(e, t, n) {
		let r = n.worked_h + n.credit_h;
		return j`<div class="tile" data-tile=${e}>
      <small>${t}</small>
      <strong>${G(r)}</strong>
      <span class="meta"
        >Soll ${G(n.target_h)} ·
        ${K(r - n.target_h)}</span
      >
    </div>`;
	}
	body(e) {
		return j`
      <div class="status" data-status>${Ke[e.status]}</div>
      <div class="tiles">
        ${this._flag("show_today") ? this._period("today", "Heute", e.today) : N}
        ${this._flag("show_week") ? this._period("week", "Woche", e.week) : N}
        ${this._flag("show_balance") ? j`<div class="tile" data-tile="balance">
                <small>Saldo</small>
                <strong>${K(e.balance_h)}</strong>
                <span class="meta"
                  >inkl. heute ${K(e.balance_incl_today_h)}</span
                >
              </div>` : N}
      </div>
    `;
	}
	static styles = [Q, o`
      .status {
        font-size: 13px;
        color: var(--secondary-text-color);
        margin-bottom: 8px;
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
    `];
}, Je = class extends $ {
	defaultTitle = "Woche";
	message() {
		return { type: "arbeitszeit/week" };
	}
	_bar(e, t) {
		let n = (e) => `${Math.round(e / t * 100)}%`, r = this._flag("show_einsatz");
		return j`<div class="bar">
      <div class="target" data-target style="bottom:${n(e.target_h)}"></div>
      <div class="stack">
        ${r && e.einsatz_credit_h > 0 ? j`<div
                class="einsatz"
                data-einsatz
                style="height:${n(e.einsatz_credit_h)}"
              ></div>` : N}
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
		return j`
      <div class="head">
        <span>${Y(e.week_start, e.week_end)}</span>
        <span class="meta"
          >Ist ${G(e.totals.worked_h + e.totals.credit_h)} ·
          Soll ${G(e.totals.target_h)}</span
        >
      </div>
      <div class="days">
        ${e.days.map((i) => j`<div
              class="day ${i.date === e.today ? "today" : ""}"
              data-day=${i.date}
            >
              ${this._bar(i, r)}
              <strong>${G(n(i))}</strong>
              ${t && i.einsatz_credit_h > 0 ? j`<small class="einsatz-text"
                      >+${G(i.einsatz_credit_h)} Einsatz</small
                    >` : N}
              <small
                >${q(X(i.date))}
                ${J(i.date)}</small
              >
            </div>`)}
      </div>
    `;
	}
	static styles = [Q, o`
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
}, Ye = [
	{
		tag: "arbeitszeit-summary",
		card: qe,
		name: "Arbeitszeit: Übersicht",
		description: "Heute, Woche und Saldo auf einen Blick.",
		switches: [
			{
				name: "show_today",
				label: "Heute anzeigen",
				fallback: !0
			},
			{
				name: "show_week",
				label: "Woche anzeigen",
				fallback: !0
			},
			{
				name: "show_balance",
				label: "Saldo anzeigen",
				fallback: !0
			}
		]
	},
	{
		tag: "arbeitszeit-week",
		card: Je,
		name: "Arbeitszeit: Woche",
		description: "Balken je Tag mit Soll-Linie und Einsatz-Anrechnung.",
		switches: [{
			name: "show_einsatz",
			label: "Einsatz-Anrechnung anzeigen",
			fallback: !0
		}]
	},
	{
		tag: "arbeitszeit-sessions",
		card: Ge,
		name: "Arbeitszeit: Sitzungen",
		description: "Sitzungen der Woche, bearbeiten und löschen.",
		switches: [{
			name: "show_breaks",
			label: "Pausen anzeigen",
			fallback: !0
		}]
	},
	{
		tag: "arbeitszeit-reviews",
		card: Ue,
		name: "Arbeitszeit: Offene Fragen",
		description: "Erkannte Sitzungen und Pausenfragen beantworten.",
		switches: [{
			name: "hide_when_empty",
			label: "Ausblenden, wenn nichts offen ist",
			fallback: !1
		}]
	},
	{
		tag: "arbeitszeit-detection",
		card: Be,
		name: "Arbeitszeit: Erkennung",
		description: "Urteil, Gründe und Signale der Erkennung.",
		switches: [{
			name: "show_signals",
			label: "Signale anzeigen",
			fallback: !0
		}]
	}
], Xe = window.customCards ??= [];
for (let e of Ye) {
	let t = `${e.tag}-editor`;
	customElements.get(t) || customElements.define(t, He(e.switches)), customElements.get(e.tag) || (customElements.define(e.tag, class extends e.card {
		static getConfigElement() {
			return document.createElement(t);
		}
		static getStubConfig() {
			return { type: `custom:${e.tag}` };
		}
	}), Xe.push({
		type: e.tag,
		name: e.name,
		description: e.description,
		preview: !1
	}));
}
// src/main.ts
customElements.get("arbeitszeit-panel") || customElements.define("arbeitszeit-panel", Fe);
