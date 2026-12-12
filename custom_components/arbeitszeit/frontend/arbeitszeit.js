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
}, h = (e, t) => !l(e, t), oe = {
	attribute: !0,
	type: String,
	converter: m,
	reflect: !1,
	useDefault: !1,
	hasChanged: h
};
Symbol.metadata ??= Symbol("metadata"), f.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var g = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = oe) {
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
		return this.elementProperties.get(e) ?? oe;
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
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? h)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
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
g.elementStyles = [], g.shadowRootOptions = { mode: "open" }, g[p("elementProperties")] = /* @__PURE__ */ new Map(), g[p("finalized")] = /* @__PURE__ */ new Map(), ae?.({ ReactiveElement: g }), (f.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var _ = globalThis, se = (e) => e, v = _.trustedTypes, ce = v ? v.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, le = "$lit$", y = `lit$${Math.random().toFixed(9).slice(2)}$`, ue = "?" + y, de = `<${ue}>`, b = document, x = () => b.createComment(""), S = (e) => e === null || typeof e != "object" && typeof e != "function", C = Array.isArray, fe = (e) => C(e) || typeof e?.[Symbol.iterator] == "function", w = "[ 	\n\f\r]", T = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, E = /-->/g, D = />/g, O = RegExp(`>|${w}(?:([^\\s"'>=/]+)(${w}*=${w}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), k = /'/g, A = /"/g, j = /^(?:script|style|textarea|title)$/i, M = ((e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}))(1), N = Symbol.for("lit-noChange"), P = Symbol.for("lit-nothing"), pe = /* @__PURE__ */ new WeakMap(), F = b.createTreeWalker(b, 129);
function me(e, t) {
	if (!C(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return ce === void 0 ? t : ce.createHTML(t);
}
var he = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = T;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === T ? c[1] === "!--" ? o = E : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = O) : (j.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = O) : o = D : o === O ? c[0] === ">" ? (o = i ?? T, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? O : c[3] === "\"" ? A : k) : o === A || o === k ? o = O : o === E || o === D ? o = T : (o = O, i = void 0);
		let d = o === O && e[t + 1].startsWith("/>") ? " " : "";
		a += o === T ? n + de : l >= 0 ? (r.push(s), n.slice(0, l) + le + n.slice(l) + y + d) : n + y + (l === -2 ? t : d);
	}
	return [me(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, I = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = he(t, n);
		if (this.el = e.createElement(l, r), F.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = F.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(le)) {
					let t = u[o++], n = i.getAttribute(e).split(y), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? _e : r[1] === "?" ? ve : r[1] === "@" ? ye : z
					}), i.removeAttribute(e);
				} else e.startsWith(y) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (j.test(i.tagName)) {
					let e = i.textContent.split(y), t = e.length - 1;
					if (t > 0) {
						i.textContent = v ? v.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], x()), F.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], x());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === ue) c.push({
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
		let n = b.createElement("template");
		return n.innerHTML = e, n;
	}
};
function L(e, t, n = e, r) {
	if (t === N) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = S(t) ? void 0 : t._$litDirective$;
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
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? b).importNode(t, !0);
		F.currentNode = r;
		let i = F.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new R(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new be(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = F.nextNode(), a++);
		}
		return F.currentNode = b, r;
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
		this.type = 2, this._$AH = P, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
		e = L(this, e, t), S(e) ? e === P || e == null || e === "" ? (this._$AH !== P && this._$AR(), this._$AH = P) : e !== this._$AH && e !== N && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? fe(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== P && S(this._$AH) ? this._$AA.nextSibling.data = e : this.T(b.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = I.createElement(me(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new ge(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = pe.get(e.strings);
		return t === void 0 && pe.set(e.strings, t = new I(e)), t;
	}
	k(t) {
		C(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(x()), this.O(x()), this, this.options)) : r = n[i], r._$AI(a), i++;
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
}, z = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = P, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = P;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = L(this, e, t, 0), a = !S(e) || e !== this._$AH && e !== N, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = L(this, r[n + o], t, o), s === N && (s = this._$AH[o]), a ||= !S(s) || s !== this._$AH[o], s === P ? e = P : e !== P && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === P ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, _e = class extends z {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === P ? void 0 : e;
	}
}, ve = class extends z {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== P);
	}
}, ye = class extends z {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = L(this, e, t, 0) ?? P) === N) return;
		let n = this._$AH, r = e === P && n !== P || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== P && (n === P || r);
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
(0, _.litHtmlPolyfillSupport)?.(I, R), (_.litHtmlVersions ??= []).push("3.3.3");
var xe = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new R(t.insertBefore(x(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, B = globalThis, V = class extends g {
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
		return N;
	}
};
V._$litElement$ = !0, V.finalized = !0, B.litElementHydrateSupport?.({ LitElement: V }), (0, B.litElementPolyfillSupport)?.({ LitElement: V }), (B.litElementVersions ??= []).push("4.2.2");
// src/logic/edit.ts
var Se = /^([01]?\d|2[0-3]):[0-5]\d$/;
function H(e) {
	return Se.test(e);
}
function U(e) {
	return e.length === 4 ? `0${e}` : e;
}
function Ce(e, t) {
	let n = { session_id: e.id }, r = U(t.start), i = U(t.end);
	return r !== e.start_time && (n.start = `${e.date} ${r}:00`), i !== "" && i !== e.end_time && (n.end = `${e.end_date ?? e.date} ${i}:00`), t.note !== e.note && (n.note = t.note), Object.keys(n).length > 1 ? n : null;
}
var we = "arbeitszeit", Te = "Validation error: ";
function Ee(e, t) {
	if (typeof e == "string" && e) return e;
	if (e instanceof Error && e.message) return e.message;
	if (typeof e == "object" && e) {
		let n = e;
		if (t && n.translation_domain === we && typeof n.translation_key == "string") {
			let e = t(`component.${we}.exceptions.${n.translation_key}.message`, n.translation_placeholders ?? {});
			if (e) return e;
		}
		if (typeof n.message == "string" && n.message) return n.message.startsWith(Te) ? n.message.slice(18) : n.message;
	}
	return "Unbekannter Fehler";
}
// src/logic/week.ts
function De(e, t) {
	let [n, r, i] = e.split("-").map(Number);
	return new Date(Date.UTC(n, r - 1, i + 7 * t)).toISOString().slice(0, 10);
}
function Oe(e, t) {
	return t >= e && t < De(e, 1);
}
// src/cards/base.ts
var ke = 6e4, W = o`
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
`, G = class extends V {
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
		}, ke), this._subscribe();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), clearInterval(this._timer), this._unsubscribe?.(), this._unsubscribe = void 0;
	}
	async _subscribe() {
		let e = this.hass;
		if (!(!e?.connection || this._unsubscribe || this._subscribing)) {
			this._subscribing = !0;
			try {
				let t = await e.connection.subscribeMessage(() => {
					this.busy() || this._load();
				}, { type: "arbeitszeit/subscribe" });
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
		if (this.hass && this._config) {
			if (!this._started) try {
				await this.hass.loadBackendTranslation("exceptions", "arbeitszeit");
			} catch {}
			this._started = !0;
			try {
				this._data = await this.hass.callWS(this.message()), this._error = void 0;
			} catch (e) {
				this._error = Ee(e);
			}
		}
	}
	_errorText(e) {
		return Ee(e, (e, t) => this.hass.localize(e, t));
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
		return e ? M`<div class="error" data-error role="alert">${e}</div>` : P;
	}
	render() {
		let e = this._config?.title ?? this.defaultTitle, t;
		return t = this._error ? M`<div class="unavailable" data-unavailable>
        ${this._error}
      </div>` : this.hass ? this._data ? M`${this._renderError(this._actionError)}${this.body(this._data)}` : M`<p class="meta">Lädt …</p>` : M`<div class="unavailable" data-unavailable>
        Warte auf Home Assistant …
      </div>`, M`<div class="card">
      ${e ? M`<h2 class="title">${e}</h2>` : P}${t}
    </div>`;
	}
	static styles = W;
}, K = class extends G {
	static properties = {
		...G.properties,
		_editing: { state: !0 },
		_editError: { state: !0 },
		_confirmDelete: { state: !0 }
	};
	_weekStart;
	message() {
		return {
			type: "arbeitszeit/week",
			...this._weekStart && { week_start: this._weekStart }
		};
	}
	busy() {
		return !!this._editing;
	}
	async _go(e) {
		this._data && (this._weekStart = e === "today" ? void 0 : De(this._data.week_start, e), this._editing = void 0, this._confirmDelete = void 0, await this._load());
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
		let n = Ce(e, t);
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
}, Ae = [
	"Mo",
	"Di",
	"Mi",
	"Do",
	"Fr",
	"Sa",
	"So"
], je = (e) => String(e).padStart(2, "0");
function q(e) {
	return Math.round(e * 60);
}
function J(e) {
	let t = Math.abs(q(e)), n = `${Math.floor(t / 60)}:${je(t % 60)}`;
	return q(e) < 0 ? `−${n}` : n;
}
function Y(e) {
	let t = q(e);
	return t === 0 ? "±0:00" : `${t > 0 ? "+" : ""}${J(e)}`;
}
function X(e) {
	return Ae[e] ?? "";
}
function Z(e) {
	let [, t, n] = e.split("-");
	return `${n}.${t}.`;
}
function Me(e) {
	let [t, n, r] = e.split("-").map(Number), i = new Date(Date.UTC(t, n - 1, r)), a = i.getUTCDay() || 7;
	i.setUTCDate(i.getUTCDate() + 4 - a);
	let o = Date.UTC(i.getUTCFullYear(), 0, 1);
	return Math.ceil(((i.getTime() - o) / 864e5 + 1) / 7);
}
function Q(e, t) {
	return `KW ${Me(e)} · ${Z(e)}–${Z(t)}${t.slice(0, 4)}`;
}
function $(e) {
	let [t, n, r] = e.split("-").map(Number);
	return (new Date(Date.UTC(t, n - 1, r)).getUTCDay() + 6) % 7;
}
// src/panel.ts
var Ne = {
	sitzung_nachtragen: "Sitzung nachtragen",
	sitzung_korrigieren: "Sitzung korrigieren",
	abwesenheit_eintragen: "Urlaub / Krank",
	gebuchte_stunden: "Gebuchte Stunden",
	saldo_korrektur: "Saldo-Korrektur",
	einsatz_bearbeiten: "Einsatz bearbeiten",
	erkennung_korrigieren: "Erkennung korrigieren"
}, Pe = {
	work: "Arbeit",
	einsatz: "Einsatz"
}, Fe = {
	urlaub: "Urlaub",
	krank: "Krank",
	gleittag: "Gleittag",
	sonstiges: "Sonstiges",
	buerotag: "Bürotag"
}, Ie = class extends K {
	static properties = {
		...K.properties,
		narrow: {
			type: Boolean,
			reflect: !0
		},
		_correcting: { state: !0 },
		_correctError: { state: !0 }
	};
	defaultTitle = "Arbeitszeit";
	constructor() {
		super(), this.narrow = !1, this._config = { type: "panel" };
	}
	body() {
		throw Error("the panel renders itself");
	}
	_setCorrection(e, t) {
		this._correcting &&= {
			...this._correcting,
			[e]: t
		};
	}
	_startCorrection(e) {
		this._correcting = {
			id: e.id,
			start: e.start_time,
			end: e.end_time,
			note: ""
		}, this._correctError = void 0, this._editing = void 0;
	}
	async _saveCorrection(e) {
		let t = this._correcting;
		if (t) {
			if (!H(t.start) || !H(t.end)) this._correctError = "Bitte die Uhrzeit als HH:MM eingeben.";
			else {
				this._correctError = void 0;
				try {
					await this._service("review_shadow", {
						session_id: e.id,
						decision: "correct",
						start: `${e.date} ${U(t.start)}:00`,
						end: `${e.end_date} ${U(t.end)}:00`
					});
				} catch (e) {
					this._correctError = this._errorText(e);
					return;
				}
				this._correcting = void 0, await this._load();
			}
		}
	}
	_openForm(e) {
		this.dispatchEvent(new CustomEvent("hass-more-info", {
			detail: { entityId: e },
			bubbles: !0,
			composed: !0
		}));
	}
	_renderSession(e) {
		let t = this._editing?.id === e.id ? this._editing : void 0;
		if (t) return M`<li class="session editing" data-session=${e.id}>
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
		return M`<li class="session" data-session=${e.id}>
      <span class="times">
        ${e.start_time}–${e.end_time ?? "läuft"}
      </span>
      <span class="kind ${e.kind}">${Pe[e.kind]}</span>
      ${e.note ? M`<span class="note-text">${e.note}</span>` : P}
      ${e.breaks.map((e) => M`<span class="break"
            >Pause ${e.start_time}–${e.end_time}
            ${e.status === "deducted" ? "(abgezogen)" : ""}</span
          >`)}
      <span class="buttons">
        ${n ? M`<button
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
                </button>` : M`<button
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
		let n = $(e.date), r = e.worked_h + e.einsatz_credit_h, i = e.target_h > 0 ? Math.min(r / e.target_h, 1) : +(r > 0);
		return M`<section
      class="day ${e.date === t ? "today" : ""}"
      data-day=${e.date}
    >
      <header>
        <strong>${X(n)} ${Z(e.date)}</strong>
        ${e.absence ? M`<span class="badge"
                >${Fe[e.absence] ?? e.absence}</span
              >` : P}
        <span class="figures">
          Ist ${J(r)} · Soll ${J(e.target_h)}
          ${e.target_h > 0 || r > 0 ? M`· ${Y(r - e.target_h)}` : P}
        </span>
      </header>
      <div class="bar">
        <div style="width:${Math.round(i * 100)}%"></div>
      </div>
      ${e.einsatz_credit_h > 0 ? M`<div class="meta">
              Einsatz angerechnet ${J(e.einsatz_credit_h)}
            </div>` : P}
      ${e.booked_h === null ? P : M`<div class="meta">
              Gebucht ${J(e.booked_h)}
              ${e.diff_h === null ? P : M`(${Y(e.diff_h)})`}
            </div>`}
      ${e.sessions.length ? M`<ul>
              ${e.sessions.map((e) => this._renderSession(e))}
            </ul>` : P}
    </section>`;
	}
	_renderReview(e, t) {
		let n = this._correcting?.id === e.id ? this._correcting : void 0, r = t.forms.erkennung_korrigieren;
		return M`<div class="question" data-review=${e.id}>
      <span>${e.text}</span>
      ${n ? M`<div class="fields">
                <label
                  >Beginn
                  <input
                    type="time"
                    data-field="start"
                    .value=${n.start}
                    @input=${(e) => this._setCorrection("start", e.target.value)}
                /></label>
                <label
                  >Ende
                  <input
                    type="time"
                    data-field="end"
                    .value=${n.end}
                    @input=${(e) => this._setCorrection("end", e.target.value)}
                /></label>
              </div>
              ${this._renderError(this._correctError)}
              <span class="buttons">
                <button
                  class="primary"
                  data-action="save-correction"
                  @click=${() => this._saveCorrection(e)}
                >
                  Korrektur speichern
                </button>
                <button
                  data-action="cancel-correction"
                  @click=${() => {
			this._correcting = void 0, this._correctError = void 0;
		}}
                >
                  Abbrechen
                </button>
              </span>` : M`<span class="buttons">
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
              ${r ? M`<button
                      data-action="correct-form"
                      @click=${() => this._openForm(r)}
                    >
                      Formular
                    </button>` : P}
            </span>`}
    </div>`;
	}
	_renderQuestions(e) {
		return !e.open_reviews.length && !e.pending_breaks.length ? P : M`<section class="questions">
      <h2>Offene Fragen</h2>
      ${e.open_reviews.map((t) => this._renderReview(t, e))}
      ${e.pending_breaks.map((e) => M`<div class="question" data-break=${e.id}>
            <span>
              Pause ${Z(e.date)} ${e.start_time}–${e.end_time} abziehen?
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
		let t = Object.keys(Ne).filter((t) => e.forms[t] && t !== "erkennung_korrigieren");
		return M`<section class="forms">
      <h2>Formulare</h2>
      ${t.length ? M`<div class="buttons">
              ${t.map((t) => M`<button
                    data-form=${t}
                    @click=${() => this._openForm(e.forms[t])}
                  >
                    ${Ne[t]}
                  </button>`)}
            </div>` : M`<p class="meta">
              Noch keine Formular-Skripte angelegt (Blueprints „Arbeitszeit:
              …“).
            </p>`}
    </section>`;
	}
	render() {
		let e = this._data;
		return M`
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
        ${e ? M`
                <nav class="weeknav">
                  <button
                    data-action="prev-week"
                    @click=${() => this._go(-1)}
                    aria-label="Vorige Woche"
                  >
                    ‹
                  </button>
                  <span class="label"
                    >${Q(e.week_start, e.week_end)}</span
                  >
                  <button
                    data-action="next-week"
                    @click=${() => this._go(1)}
                    aria-label="Nächste Woche"
                  >
                    ›
                  </button>
                  ${Oe(e.week_start, e.today) ? P : M`<button
                          data-action="this-week"
                          @click=${() => this._go("today")}
                        >
                          Heute
                        </button>`}
                </nav>
                <div class="totals">
                  <div>
                    <small>Ist</small
                    >${J(e.totals.worked_h + e.totals.credit_h)}
                  </div>
                  <div>
                    <small>Soll</small>${J(e.totals.target_h)}
                  </div>
                  <div>
                    <small>Differenz</small>${Y(e.totals.delta_h)}
                  </div>
                </div>
                ${this._renderQuestions(e)}
                ${e.days.map((t) => this._renderDay(t, e.today))}
                ${this._renderForms(e)}
              ` : this._error ? P : M`<p class="meta">Lädt …</p>`}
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
var Be = class extends G {
	defaultTitle = "Erkennung";
	message() {
		return { type: "arbeitszeit/detection" };
	}
	body(e) {
		return M`
      <div class="verdict" data-verdict>
        ${Le[e.verdict] ?? e.verdict}
        <span class="meta"
          >${e.mode === "shadow" ? "Schattenmodus" : "Live"}</span
        >
      </div>
      ${e.reasons.length ? M`<ul class="reasons">
              ${e.reasons.map((e) => M`<li>${e}</li>`)}
            </ul>` : P}
      ${this._flag("show_signals") ? M`<div class="signals">
                ${Object.entries(Re).map(([t, n]) => M`<div data-signal=${t}>
                      <span class="meta">${n}</span>
                      <strong>${ze(e.signals[t])}</strong>
                    </div>`)}
              </div>
              ${e.power_w === null ? P : M`<p class="meta">
                      Leistung ${e.power_w}
                      W${e.baseline_w === null ? P : M` (Grundlast ${e.baseline_w} W)`}
                    </p>`}` : P}
    `;
	}
	static styles = [W, o`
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
		return e ? M`<div class="editor">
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
			return M`<label class="row check"
          ><input
            type="checkbox"
            data-field=${t.name}
            .checked=${r}
            @change=${(e) => this._switch(t.name, e.target.checked)}
          />
          ${t.label}</label
        >`;
		})}
    </div>` : M``;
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
var Ue = class extends K {
	static properties = {
		...K.properties,
		_correcting: { state: !0 },
		_correctError: { state: !0 }
	};
	defaultTitle = "Offene Fragen";
	_hidden() {
		return !!this._data && !this._error && !this._data.open_reviews.length && !this._data.pending_breaks.length && this._flag("hide_when_empty", !1);
	}
	render() {
		return this._hidden() ? P : super.render();
	}
	updated() {
		this.toggleAttribute("hidden", this._hidden());
	}
	busy() {
		return !!this._correcting;
	}
	_startCorrection(e) {
		this._correcting = {
			id: e.id,
			startDate: e.date,
			endDate: e.end_date,
			start: e.start_time,
			end: e.end_time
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
		let t = (e, t, n) => M`<label
        >${t}
        <input
          type="time"
          data-field=${e}
          .value=${n}
          @input=${(t) => this._setCorrection(e, t.target.value)}
      /></label>`;
		return M`<div class="fields">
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
	body(e) {
		return !e.open_reviews.length && !e.pending_breaks.length ? M`<p class="meta">Keine offenen Fragen.</p>` : M`
      ${e.open_reviews.map((e) => M`<div class="question" data-review=${e.id}>
            <span>${e.text}</span>
            ${this._correcting?.id === e.id ? this._renderCorrection(this._correcting) : M`<span class="buttons">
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
      ${e.pending_breaks.map((e) => M`<div class="question" data-break=${e.id}>
            <span
              >Pause ${Z(e.date)} ${e.start_time}–${e.end_time}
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
	static styles = [W, o`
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
}, Ge = class extends K {
	defaultTitle = "Sitzungen";
	_input(e, t, n, r) {
		return M`<label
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
		if (t) return M`<li class="session editing" data-session=${e.id}>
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
		return M`<li class="session" data-session=${e.id}>
      <span class="times">${e.start_time}–${e.end_time ?? "läuft"}</span>
      <span class="kind ${e.kind}">${We[e.kind]}</span>
      ${e.note ? M`<span class="meta">${e.note}</span>` : P}
      ${this._flag("show_breaks") ? e.breaks.map((e) => M`<span class="meta"
                  >Pause
                  ${e.start_time}–${e.end_time}${e.status === "deducted" ? " (abgezogen)" : ""}</span
                >`) : P}
      <span class="buttons">
        ${n ? M`<button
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
                </button>` : M`<button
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
		return M`
      <nav class="weeknav">
        <button
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${() => this._go(-1)}
        >
          ‹
        </button>
        <span class="label">${Q(e.week_start, e.week_end)}</span>
        <button
          data-action="next-week"
          aria-label="Nächste Woche"
          @click=${() => this._go(1)}
        >
          ›
        </button>
        ${Oe(e.week_start, e.today) ? P : M`<button
                data-action="this-week"
                @click=${() => this._go("today")}
              >
                Heute
              </button>`}
      </nav>
      ${t.length ? t.map((e) => M`<section data-day=${e.date}>
                  <strong
                    >${X($(e.date))}
                    ${Z(e.date)}</strong
                  >
                  <ul>
                    ${e.sessions.map((e) => this._renderSession(e))}
                  </ul>
                </section>`) : M`<p class="meta">Keine Sitzungen in dieser Woche.</p>`}
    `;
	}
	static styles = [W, o`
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
}, qe = class extends G {
	defaultTitle = "Arbeitszeit";
	message() {
		return { type: "arbeitszeit/summary" };
	}
	_period(e, t, n) {
		return M`<div class="tile" data-tile=${e}>
      <small>${t}</small>
      <strong>${J(n.worked_h + n.credit_h)}</strong>
      <span class="meta"
        >Soll ${J(n.target_h)} · ${Y(n.delta_h)}</span
      >
    </div>`;
	}
	body(e) {
		return M`
      <div class="status" data-status>${Ke[e.status]}</div>
      <div class="tiles">
        ${this._flag("show_today") ? this._period("today", "Heute", e.today) : P}
        ${this._flag("show_week") ? this._period("week", "Woche", e.week) : P}
        ${this._flag("show_balance") ? M`<div class="tile" data-tile="balance">
                <small>Saldo</small>
                <strong>${Y(e.balance_h)}</strong>
                <span class="meta"
                  >inkl. heute ${Y(e.balance_incl_today_h)}</span
                >
              </div>` : P}
      </div>
    `;
	}
	static styles = [W, o`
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
}, Je = class extends G {
	defaultTitle = "Woche";
	message() {
		return { type: "arbeitszeit/week" };
	}
	_bar(e, t) {
		let n = (e) => `${Math.round(e / t * 100)}%`, r = this._flag("show_einsatz");
		return M`<div class="bar">
      <div class="target" data-target style="bottom:${n(e.target_h)}"></div>
      <div class="stack">
        ${r && e.einsatz_credit_h > 0 ? M`<div
                class="einsatz"
                data-einsatz
                style="height:${n(e.einsatz_credit_h)}"
              ></div>` : P}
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
		return M`
      <div class="head">
        <span>${Q(e.week_start, e.week_end)}</span>
        <span class="meta"
          >Ist
          ${J(e.days.reduce((e, t) => e + n(t), 0))} ·
          Soll ${J(e.totals.target_h)}</span
        >
      </div>
      <div class="days">
        ${e.days.map((i) => M`<div
              class="day ${i.date === e.today ? "today" : ""}"
              data-day=${i.date}
            >
              ${this._bar(i, r)}
              <strong>${J(n(i))}</strong>
              ${t && i.einsatz_credit_h > 0 ? M`<small class="einsatz-text"
                      >+${J(i.einsatz_credit_h)} Einsatz</small
                    >` : P}
              <small
                >${X($(i.date))}
                ${Z(i.date)}</small
              >
            </div>`)}
      </div>
    `;
	}
	static styles = [W, o`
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
		description: "Urteil, Gründe und Signale der Erkennung (aktualisiert sich alle 60 s).",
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
customElements.get("arbeitszeit-panel") || customElements.define("arbeitszeit-panel", Ie);
