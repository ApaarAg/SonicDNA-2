var so = { exports: {} }, sf = {};
/**
 * @license React
 * react-jsx-runtime.production.js
 *
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */
var z1;
function Ey() {
  if (z1) return sf;
  z1 = 1;
  var i = Symbol.for("react.transitional.element"), o = Symbol.for("react.fragment");
  function r(s, O, M) {
    var V = null;
    if (M !== void 0 && (V = "" + M), O.key !== void 0 && (V = "" + O.key), "key" in O) {
      M = {};
      for (var W in O)
        W !== "key" && (M[W] = O[W]);
    } else M = O;
    return O = M.ref, {
      $$typeof: i,
      type: s,
      key: V,
      ref: O !== void 0 ? O : null,
      props: M
    };
  }
  return sf.Fragment = o, sf.jsx = r, sf.jsxs = r, sf;
}
var O1;
function Ty() {
  return O1 || (O1 = 1, so.exports = Ey()), so.exports;
}
var Wt = Ty(), ro = { exports: {} }, k = {};
/**
 * @license React
 * react.production.js
 *
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */
var M1;
function Ay() {
  if (M1) return k;
  M1 = 1;
  var i = Symbol.for("react.transitional.element"), o = Symbol.for("react.portal"), r = Symbol.for("react.fragment"), s = Symbol.for("react.strict_mode"), O = Symbol.for("react.profiler"), M = Symbol.for("react.consumer"), V = Symbol.for("react.context"), W = Symbol.for("react.forward_ref"), L = Symbol.for("react.suspense"), d = Symbol.for("react.memo"), U = Symbol.for("react.lazy"), b = Symbol.for("react.activity"), H = Symbol.for("react.view_transition"), ul = Symbol.iterator;
  function Yl(y) {
    return y === null || typeof y != "object" ? null : (y = ul && y[ul] || y["@@iterator"], typeof y == "function" ? y : null);
  }
  var Hl = {
    isMounted: function() {
      return !1;
    },
    enqueueForceUpdate: function() {
    },
    enqueueReplaceState: function() {
    },
    enqueueSetState: function() {
    }
  }, cl = Object.assign, kl = {};
  function Vl(y, D, q) {
    this.props = y, this.context = D, this.refs = kl, this.updater = q || Hl;
  }
  Vl.prototype.isReactComponent = {}, Vl.prototype.setState = function(y, D) {
    if (typeof y != "object" && typeof y != "function" && y != null)
      throw Error(
        "takes an object of state variables to update or a function which returns an object of state variables."
      );
    this.updater.enqueueSetState(this, y, D, "setState");
  }, Vl.prototype.forceUpdate = function(y) {
    this.updater.enqueueForceUpdate(this, y, "forceUpdate");
  };
  function $t() {
  }
  $t.prototype = Vl.prototype;
  function Nt(y, D, q) {
    this.props = y, this.context = D, this.refs = kl, this.updater = q || Hl;
  }
  var pt = Nt.prototype = new $t();
  pt.constructor = Nt, cl(pt, Vl.prototype), pt.isPureReactComponent = !0;
  var at = Array.isArray;
  function P() {
  }
  var Q = { H: null, A: null, T: null, S: null }, Pl = Object.prototype.hasOwnProperty;
  function Zl(y, D, q) {
    var G = q.ref;
    return {
      $$typeof: i,
      type: y,
      key: D,
      ref: G !== void 0 ? G : null,
      props: q
    };
  }
  function mt(y, D) {
    return Zl(y.type, D, y.props);
  }
  function lt(y) {
    return typeof y == "object" && y !== null && y.$$typeof === i;
  }
  function Bt(y) {
    var D = { "=": "=0", ":": "=2" };
    return "$" + y.replace(/[=:]/g, function(q) {
      return D[q];
    });
  }
  var Ee = /\/+/g;
  function Kl(y, D) {
    return typeof y == "object" && y !== null && y.key != null ? Bt("" + y.key) : D.toString(36);
  }
  function N(y) {
    switch (y.status) {
      case "fulfilled":
        return y.value;
      case "rejected":
        throw y.reason;
      default:
        switch (typeof y.status == "string" ? y.then(P, P) : (y.status = "pending", y.then(
          function(D) {
            y.status === "pending" && (y.status = "fulfilled", y.value = D);
          },
          function(D) {
            y.status === "pending" && (y.status = "rejected", y.reason = D);
          }
        )), y.status) {
          case "fulfilled":
            return y.value;
          case "rejected":
            throw y.reason;
        }
    }
    throw y;
  }
  function Z(y, D, q, G, $) {
    var ol = typeof y;
    (ol === "undefined" || ol === "boolean") && (y = null);
    var gl = !1;
    if (y === null) gl = !0;
    else
      switch (ol) {
        case "bigint":
        case "string":
        case "number":
          gl = !0;
          break;
        case "object":
          switch (y.$$typeof) {
            case i:
            case o:
              gl = !0;
              break;
            case U:
              return gl = y._init, Z(
                gl(y._payload),
                D,
                q,
                G,
                $
              );
          }
      }
    if (gl)
      return $ = $(y), gl = G === "" ? "." + Kl(y, 0) : G, at($) ? (q = "", gl != null && (q = gl.replace(Ee, "$&/") + "/"), Z($, D, q, "", function(It) {
        return It;
      })) : $ != null && (lt($) && ($ = mt(
        $,
        q + ($.key == null || y && y.key === $.key ? "" : ("" + $.key).replace(
          Ee,
          "$&/"
        ) + "/") + gl
      )), D.push($)), 1;
    gl = 0;
    var p = G === "" ? "." : G + ":";
    if (at(y))
      for (var J = 0; J < y.length; J++)
        G = y[J], ol = p + Kl(G, J), gl += Z(
          G,
          D,
          q,
          ol,
          $
        );
    else if (J = Yl(y), typeof J == "function")
      for (y = J.call(y), J = 0; !(G = y.next()).done; )
        G = G.value, ol = p + Kl(G, J++), gl += Z(
          G,
          D,
          q,
          ol,
          $
        );
    else if (ol === "object") {
      if (typeof y.then == "function")
        return Z(
          N(y),
          D,
          q,
          G,
          $
        );
      throw D = String(y), Error(
        "Objects are not valid as a React child (found: " + (D === "[object Object]" ? "object with keys {" + Object.keys(y).join(", ") + "}" : D) + "). If you meant to render a collection of children, use an array instead."
      );
    }
    return gl;
  }
  function K(y, D, q) {
    if (y == null) return y;
    var G = [], $ = 0;
    return Z(y, G, "", "", function(ol) {
      return D.call(q, ol, $++);
    }), G;
  }
  function yl(y) {
    if (y._status === -1) {
      var D = y._result, q = D();
      q.then(
        function(G) {
          (y._status === 0 || y._status === -1) && (y._status = 1, y._result = G, q.status === void 0 && (q.status = "fulfilled", q.value = G));
        },
        function(G) {
          (y._status === 0 || y._status === -1) && (y._status = 2, y._result = G, q.status === void 0 && (q.status = "rejected", q.reason = G));
        }
      ), y._status === -1 && (y._status = 0, y._result = q);
    }
    if (y._status === 1) return y._result.default;
    throw y._result;
  }
  var Sl = typeof reportError == "function" ? reportError : function(y) {
    if (typeof window == "object" && typeof window.ErrorEvent == "function") {
      var D = new window.ErrorEvent("error", {
        bubbles: !0,
        cancelable: !0,
        message: typeof y == "object" && y !== null && typeof y.message == "string" ? String(y.message) : String(y),
        error: y
      });
      if (!window.dispatchEvent(D)) return;
    } else if (typeof process == "object" && typeof process.emit == "function") {
      process.emit("uncaughtException", y);
      return;
    }
    console.error(y);
  };
  function Lt(y) {
    var D = Q.T, q = {};
    q.types = D !== null ? D.types : null, Q.T = q;
    try {
      var G = y(), $ = Q.S;
      $ !== null && $(q, G), typeof G == "object" && G !== null && typeof G.then == "function" && G.then(P, Sl);
    } catch (ol) {
      Sl(ol);
    } finally {
      D !== null && q.types !== null && (D.types = q.types), Q.T = D;
    }
  }
  function ie(y) {
    var D = Q.T;
    if (D !== null) {
      var q = D.types;
      q === null ? D.types = [y] : q.indexOf(y) === -1 && q.push(y);
    } else Lt(ie.bind(null, y));
  }
  var we = {
    map: K,
    forEach: function(y, D, q) {
      K(
        y,
        function() {
          D.apply(this, arguments);
        },
        q
      );
    },
    count: function(y) {
      var D = 0;
      return K(y, function() {
        D++;
      }), D;
    },
    toArray: function(y) {
      return K(y, function(D) {
        return D;
      }) || [];
    },
    only: function(y) {
      if (!lt(y))
        throw Error(
          "React.Children.only expected to receive a single React element child."
        );
      return y;
    }
  };
  return k.Activity = b, k.Children = we, k.Component = Vl, k.Fragment = r, k.Profiler = O, k.PureComponent = Nt, k.StrictMode = s, k.Suspense = L, k.ViewTransition = H, k.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE = Q, k.__COMPILER_RUNTIME = {
    __proto__: null,
    c: function(y) {
      return Q.H.useMemoCache(y);
    }
  }, k.addTransitionType = ie, k.cache = function(y) {
    return function() {
      return y.apply(null, arguments);
    };
  }, k.cacheSignal = function() {
    return null;
  }, k.cloneElement = function(y, D, q) {
    if (y == null)
      throw Error(
        "The argument must be a React element, but you passed " + y + "."
      );
    var G = cl({}, y.props), $ = y.key;
    if (D != null)
      for (ol in D.key !== void 0 && ($ = "" + D.key), D)
        !Pl.call(D, ol) || ol === "key" || ol === "__self" || ol === "__source" || ol === "ref" && D.ref === void 0 || (G[ol] = D[ol]);
    var ol = arguments.length - 2;
    if (ol === 1) G.children = q;
    else if (1 < ol) {
      for (var gl = Array(ol), p = 0; p < ol; p++)
        gl[p] = arguments[p + 2];
      G.children = gl;
    }
    return Zl(y.type, $, G);
  }, k.createContext = function(y) {
    return y = {
      $$typeof: V,
      _currentValue: y,
      _currentValue2: y,
      _threadCount: 0,
      Provider: null,
      Consumer: null
    }, y.Provider = y, y.Consumer = {
      $$typeof: M,
      _context: y
    }, y;
  }, k.createElement = function(y, D, q) {
    var G, $ = {}, ol = null;
    if (D != null)
      for (G in D.key !== void 0 && (ol = "" + D.key), D)
        Pl.call(D, G) && G !== "key" && G !== "__self" && G !== "__source" && ($[G] = D[G]);
    var gl = arguments.length - 2;
    if (gl === 1) $.children = q;
    else if (1 < gl) {
      for (var p = Array(gl), J = 0; J < gl; J++)
        p[J] = arguments[J + 2];
      $.children = p;
    }
    if (y && y.defaultProps)
      for (G in gl = y.defaultProps, gl)
        $[G] === void 0 && ($[G] = gl[G]);
    return Zl(y, ol, $);
  }, k.createRef = function() {
    return { current: null };
  }, k.forwardRef = function(y) {
    return { $$typeof: W, render: y };
  }, k.isValidElement = lt, k.lazy = function(y) {
    return {
      $$typeof: U,
      _payload: { _status: -1, _result: y },
      _init: yl
    };
  }, k.memo = function(y, D) {
    return {
      $$typeof: d,
      type: y,
      compare: D === void 0 ? null : D
    };
  }, k.startTransition = Lt, k.unstable_useCacheRefresh = function() {
    return Q.H.useCacheRefresh();
  }, k.use = function(y) {
    return Q.H.use(y);
  }, k.useActionState = function(y, D, q) {
    return Q.H.useActionState(y, D, q);
  }, k.useCallback = function(y, D) {
    return Q.H.useCallback(y, D);
  }, k.useContext = function(y) {
    return Q.H.useContext(y);
  }, k.useDebugValue = function() {
  }, k.useDeferredValue = function(y, D) {
    return Q.H.useDeferredValue(y, D);
  }, k.useEffect = function(y, D) {
    return Q.H.useEffect(y, D);
  }, k.useEffectEvent = function(y) {
    return Q.H.useEffectEvent(y);
  }, k.useId = function() {
    return Q.H.useId();
  }, k.useImperativeHandle = function(y, D, q) {
    return Q.H.useImperativeHandle(y, D, q);
  }, k.useInsertionEffect = function(y, D) {
    return Q.H.useInsertionEffect(y, D);
  }, k.useLayoutEffect = function(y, D) {
    return Q.H.useLayoutEffect(y, D);
  }, k.useMemo = function(y, D) {
    return Q.H.useMemo(y, D);
  }, k.useOptimistic = function(y, D) {
    return Q.H.useOptimistic(y, D);
  }, k.useReducer = function(y, D, q) {
    return Q.H.useReducer(y, D, q);
  }, k.useRef = function(y) {
    return Q.H.useRef(y);
  }, k.useState = function(y) {
    return Q.H.useState(y);
  }, k.useSyncExternalStore = function(y, D, q) {
    return Q.H.useSyncExternalStore(
      y,
      D,
      q
    );
  }, k.useTransition = function() {
    return Q.H.useTransition();
  }, k.version = "19.3.1", k;
}
var D1;
function Eo() {
  return D1 || (D1 = 1, ro.exports = Ay()), ro.exports;
}
var Wu = Eo(), vo = { exports: {} }, rf = {}, mo = { exports: {} }, yo = {};
/**
 * @license React
 * scheduler.production.js
 *
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */
var R1;
function by() {
  return R1 || (R1 = 1, (function(i) {
    function o(N, Z) {
      var K = N.length;
      N.push(Z);
      l: for (; 0 < K; ) {
        var yl = K - 1 >>> 1, Sl = N[yl];
        if (0 < O(Sl, Z))
          N[yl] = Z, N[K] = Sl, K = yl;
        else break l;
      }
    }
    function r(N) {
      return N.length === 0 ? null : N[0];
    }
    function s(N) {
      if (N.length === 0) return null;
      var Z = N[0], K = N.pop();
      if (K !== Z) {
        N[0] = K;
        l: for (var yl = 0, Sl = N.length, Lt = Sl >>> 1; yl < Lt; ) {
          var ie = 2 * (yl + 1) - 1, we = N[ie], y = ie + 1, D = N[y];
          if (0 > O(we, K))
            y < Sl && 0 > O(D, we) ? (N[yl] = D, N[y] = K, yl = y) : (N[yl] = we, N[ie] = K, yl = ie);
          else if (y < Sl && 0 > O(D, K))
            N[yl] = D, N[y] = K, yl = y;
          else break l;
        }
      }
      return Z;
    }
    function O(N, Z) {
      var K = N.sortIndex - Z.sortIndex;
      return K !== 0 ? K : N.id - Z.id;
    }
    if (i.unstable_now = void 0, typeof performance == "object" && typeof performance.now == "function") {
      var M = performance;
      i.unstable_now = function() {
        return M.now();
      };
    } else {
      var V = Date, W = V.now();
      i.unstable_now = function() {
        return V.now() - W;
      };
    }
    var L = [], d = [], U = 1, b = null, H = 3, ul = !1, Yl = !1, Hl = !1, cl = !1, kl = typeof setTimeout == "function" ? setTimeout : null, Vl = typeof clearTimeout == "function" ? clearTimeout : null, $t = typeof setImmediate < "u" ? setImmediate : null;
    function Nt(N) {
      for (var Z = r(d); Z !== null; ) {
        if (Z.callback === null) s(d);
        else if (Z.startTime <= N)
          s(d), Z.sortIndex = Z.expirationTime, o(L, Z);
        else break;
        Z = r(d);
      }
    }
    function pt(N) {
      if (Hl = !1, Nt(N), !Yl)
        if (r(L) !== null)
          Yl = !0, at || (at = !0, lt());
        else {
          var Z = r(d);
          Z !== null && Kl(pt, Z.startTime - N);
        }
    }
    var at = !1, P = -1, Q = 5, Pl = -1;
    function Zl() {
      return cl ? !0 : !(i.unstable_now() - Pl < Q);
    }
    function mt() {
      if (cl = !1, at) {
        var N = i.unstable_now();
        Pl = N;
        var Z = !0;
        try {
          l: {
            Yl = !1, Hl && (Hl = !1, Vl(P), P = -1), ul = !0;
            var K = H;
            try {
              t: {
                for (Nt(N), b = r(L); b !== null && !(b.expirationTime > N && Zl()); ) {
                  var yl = b.callback;
                  if (typeof yl == "function") {
                    b.callback = null, H = b.priorityLevel;
                    var Sl = yl(
                      b.expirationTime <= N
                    );
                    if (N = i.unstable_now(), typeof Sl == "function") {
                      b.callback = Sl, Nt(N), Z = !0;
                      break t;
                    }
                    b === r(L) && s(L), Nt(N);
                  } else s(L);
                  b = r(L);
                }
                if (b !== null) Z = !0;
                else {
                  var Lt = r(d);
                  Lt !== null && Kl(
                    pt,
                    Lt.startTime - N
                  ), Z = !1;
                }
              }
              break l;
            } finally {
              b = null, H = K, ul = !1;
            }
            Z = void 0;
          }
        } finally {
          Z ? lt() : at = !1;
        }
      }
    }
    var lt;
    if (typeof $t == "function")
      lt = function() {
        $t(mt);
      };
    else if (typeof MessageChannel < "u") {
      var Bt = new MessageChannel(), Ee = Bt.port2;
      Bt.port1.onmessage = mt, lt = function() {
        Ee.postMessage(null);
      };
    } else
      lt = function() {
        kl(mt, 0);
      };
    function Kl(N, Z) {
      P = kl(function() {
        N(i.unstable_now());
      }, Z);
    }
    i.unstable_IdlePriority = 5, i.unstable_ImmediatePriority = 1, i.unstable_LowPriority = 4, i.unstable_NormalPriority = 3, i.unstable_Profiling = null, i.unstable_UserBlockingPriority = 2, i.unstable_cancelCallback = function(N) {
      N.callback = null;
    }, i.unstable_forceFrameRate = function(N) {
      0 > N || 125 < N ? console.error(
        "forceFrameRate takes a positive int between 0 and 125, forcing frame rates higher than 125 fps is not supported"
      ) : Q = 0 < N ? Math.floor(1e3 / N) : 5;
    }, i.unstable_getCurrentPriorityLevel = function() {
      return H;
    }, i.unstable_next = function(N) {
      switch (H) {
        case 1:
        case 2:
        case 3:
          var Z = 3;
          break;
        default:
          Z = H;
      }
      var K = H;
      H = Z;
      try {
        return N();
      } finally {
        H = K;
      }
    }, i.unstable_requestPaint = function() {
      cl = !0;
    }, i.unstable_runWithPriority = function(N, Z) {
      switch (N) {
        case 1:
        case 2:
        case 3:
        case 4:
        case 5:
          break;
        default:
          N = 3;
      }
      var K = H;
      H = N;
      try {
        return Z();
      } finally {
        H = K;
      }
    }, i.unstable_scheduleCallback = function(N, Z, K) {
      var yl = i.unstable_now();
      switch (typeof K == "object" && K !== null ? (K = K.delay, K = typeof K == "number" && 0 < K ? yl + K : yl) : K = yl, N) {
        case 1:
          var Sl = -1;
          break;
        case 2:
          Sl = 250;
          break;
        case 5:
          Sl = 1073741823;
          break;
        case 4:
          Sl = 1e4;
          break;
        default:
          Sl = 5e3;
      }
      return Sl = K + Sl, N = {
        id: U++,
        callback: Z,
        priorityLevel: N,
        startTime: K,
        expirationTime: Sl,
        sortIndex: -1
      }, K > yl ? (N.sortIndex = K, o(d, N), r(L) === null && N === r(d) && (Hl ? (Vl(P), P = -1) : Hl = !0, Kl(pt, K - yl))) : (N.sortIndex = Sl, o(L, N), Yl || ul || (Yl = !0, at || (at = !0, lt()))), N;
    }, i.unstable_shouldYield = Zl, i.unstable_wrapCallback = function(N) {
      var Z = H;
      return function() {
        var K = H;
        H = Z;
        try {
          return N.apply(this, arguments);
        } finally {
          H = K;
        }
      };
    };
  })(yo)), yo;
}
var N1;
function _y() {
  return N1 || (N1 = 1, mo.exports = by()), mo.exports;
}
var go = { exports: {} }, Rt = {};
/**
 * @license React
 * react-dom.production.js
 *
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */
var C1;
function zy() {
  if (C1) return Rt;
  C1 = 1;
  var i = Eo();
  function o(U) {
    var b = "https://react.dev/errors/" + U;
    if (1 < arguments.length) {
      b += "?args[]=" + encodeURIComponent(arguments[1]);
      for (var H = 2; H < arguments.length; H++)
        b += "&args[]=" + encodeURIComponent(arguments[H]);
    }
    return "Minified React error #" + U + "; visit " + b + " for the full message or use the non-minified dev environment for full errors and additional helpful warnings.";
  }
  function r() {
  }
  var s = {
    d: {
      f: r,
      r: function() {
        throw Error(o(522));
      },
      D: r,
      C: r,
      L: r,
      m: r,
      X: r,
      S: r,
      M: r
    },
    p: 0,
    findDOMNode: null
  }, O = Symbol.for("react.portal"), M = Symbol.for("react.recoverable"), V = Symbol.for("react.optimistic_key");
  function W(U, b, H) {
    var ul = 3 < arguments.length && arguments[3] !== void 0 ? arguments[3] : null;
    return {
      $$typeof: O,
      key: ul == null ? null : ul === V ? V : "" + ul,
      children: U,
      containerInfo: b,
      implementation: H
    };
  }
  var L = i.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE;
  function d(U, b) {
    if (U === "font") return "";
    if (typeof b == "string")
      return b === "use-credentials" ? b : "";
  }
  return Rt.__DOM_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE = s, Rt.browser = function(U) {
    return { $$typeof: M, _reason: U };
  }, Rt.createPortal = function(U, b) {
    var H = 2 < arguments.length && arguments[2] !== void 0 ? arguments[2] : null;
    if (!b || b.nodeType !== 1 && b.nodeType !== 9 && b.nodeType !== 11)
      throw Error(o(299));
    return W(U, b, null, H);
  }, Rt.flushSync = function(U) {
    var b = L.T, H = s.p;
    try {
      if (L.T = null, s.p = 2, U) return U();
    } finally {
      L.T = b, s.p = H, s.d.f();
    }
  }, Rt.preconnect = function(U, b) {
    typeof U == "string" && (b ? (b = b.crossOrigin, b = typeof b == "string" ? b === "use-credentials" ? b : "" : void 0) : b = null, s.d.C(U, b));
  }, Rt.prefetchDNS = function(U) {
    typeof U == "string" && s.d.D(U);
  }, Rt.preinit = function(U, b) {
    if (typeof U == "string" && b && typeof b.as == "string") {
      var H = b.as, ul = d(H, b.crossOrigin), Yl = typeof b.integrity == "string" ? b.integrity : void 0, Hl = typeof b.fetchPriority == "string" ? b.fetchPriority : void 0;
      H === "style" ? s.d.S(
        U,
        typeof b.precedence == "string" ? b.precedence : void 0,
        {
          crossOrigin: ul,
          integrity: Yl,
          fetchPriority: Hl
        }
      ) : H === "script" && s.d.X(U, {
        crossOrigin: ul,
        integrity: Yl,
        fetchPriority: Hl,
        nonce: typeof b.nonce == "string" ? b.nonce : void 0
      });
    }
  }, Rt.preinitModule = function(U, b) {
    if (typeof U == "string")
      if (typeof b == "object" && b !== null) {
        if (b.as == null || b.as === "script") {
          var H = d(
            b.as,
            b.crossOrigin
          );
          s.d.M(U, {
            crossOrigin: H,
            integrity: typeof b.integrity == "string" ? b.integrity : void 0,
            nonce: typeof b.nonce == "string" ? b.nonce : void 0,
            fetchPriority: typeof b.fetchPriority == "string" ? b.fetchPriority : void 0
          });
        }
      } else b == null && s.d.M(U);
  }, Rt.preload = function(U, b) {
    if (typeof U == "string" && typeof b == "object" && b !== null && typeof b.as == "string") {
      var H = b.as, ul = d(H, b.crossOrigin);
      s.d.L(U, H, {
        crossOrigin: ul,
        integrity: typeof b.integrity == "string" ? b.integrity : void 0,
        nonce: typeof b.nonce == "string" ? b.nonce : void 0,
        type: typeof b.type == "string" ? b.type : void 0,
        fetchPriority: typeof b.fetchPriority == "string" ? b.fetchPriority : void 0,
        referrerPolicy: typeof b.referrerPolicy == "string" ? b.referrerPolicy : void 0,
        imageSrcSet: typeof b.imageSrcSet == "string" ? b.imageSrcSet : void 0,
        imageSizes: typeof b.imageSizes == "string" ? b.imageSizes : void 0,
        media: typeof b.media == "string" ? b.media : void 0
      });
    }
  }, Rt.preloadModule = function(U, b) {
    if (typeof U == "string")
      if (b) {
        var H = d(b.as, b.crossOrigin);
        s.d.m(U, {
          as: typeof b.as == "string" && b.as !== "script" ? b.as : void 0,
          crossOrigin: H,
          integrity: typeof b.integrity == "string" ? b.integrity : void 0,
          nonce: typeof b.nonce == "string" ? b.nonce : void 0,
          fetchPriority: typeof b.fetchPriority == "string" ? b.fetchPriority : void 0
        });
      } else s.d.m(U);
  }, Rt.requestFormReset = function(U) {
    s.d.r(U);
  }, Rt.unstable_batchedUpdates = function(U, b) {
    return U(b);
  }, Rt.useFormState = function(U, b, H) {
    return L.H.useFormState(U, b, H);
  }, Rt.useFormStatus = function() {
    return L.H.useHostTransitionStatus();
  }, Rt.version = "19.3.1", Rt;
}
var U1;
function Oy() {
  if (U1) return go.exports;
  U1 = 1;
  function i() {
    if (!(typeof __REACT_DEVTOOLS_GLOBAL_HOOK__ > "u" || typeof __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE != "function"))
      try {
        __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE(i);
      } catch (o) {
        console.error(o);
      }
  }
  return i(), go.exports = zy(), go.exports;
}
/**
 * @license React
 * react-dom-client.production.js
 *
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */
var H1;
function My() {
  if (H1) return rf;
  H1 = 1;
  var i = _y(), o = Eo(), r = Oy();
  function s(l) {
    var t = "https://react.dev/errors/" + l;
    if (1 < arguments.length) {
      t += "?args[]=" + encodeURIComponent(arguments[1]);
      for (var e = 2; e < arguments.length; e++)
        t += "&args[]=" + encodeURIComponent(arguments[e]);
    }
    return "Minified React error #" + l + "; visit " + t + " for the full message or use the non-minified dev environment for full errors and additional helpful warnings.";
  }
  function O(l) {
    return !(!l || l.nodeType !== 1 && l.nodeType !== 9 && l.nodeType !== 11);
  }
  function M(l) {
    for (var t = l, e = t; e && !e.alternate; )
      t = e, (t.flags & 4098) !== 0 && (l = t.return), e = t.return;
    for (; t.return; ) t = t.return;
    return t.tag === 3 ? l : null;
  }
  function V(l) {
    if (l.tag === 13) {
      var t = l.memoizedState;
      if (t === null && (l = l.alternate, l !== null && (t = l.memoizedState)), t !== null) return t.dehydrated;
    }
    return null;
  }
  function W(l) {
    if (l.tag === 31) {
      var t = l.memoizedState;
      if (t === null && (l = l.alternate, l !== null && (t = l.memoizedState)), t !== null) return t.dehydrated;
    }
    return null;
  }
  function L(l) {
    if (M(l) !== l)
      throw Error(s(188));
  }
  function d(l) {
    var t = l.alternate;
    if (!t) {
      if (t = M(l), t === null) throw Error(s(188));
      return t !== l ? null : l;
    }
    for (var e = l, u = t; ; ) {
      var a = e.return;
      if (a === null) break;
      var n = a.alternate;
      if (n === null) {
        if (u = a.return, u !== null) {
          e = u;
          continue;
        }
        break;
      }
      if (a.child === n.child) {
        for (n = a.child; n; ) {
          if (n === e) return L(a), l;
          if (n === u) return L(a), t;
          n = n.sibling;
        }
        throw Error(s(188));
      }
      if (e.return !== u.return) e = a, u = n;
      else {
        for (var f = !1, c = a.child; c; ) {
          if (c === e) {
            f = !0, e = a, u = n;
            break;
          }
          if (c === u) {
            f = !0, u = a, e = n;
            break;
          }
          c = c.sibling;
        }
        if (!f) {
          for (c = n.child; c; ) {
            if (c === e) {
              f = !0, e = n, u = a;
              break;
            }
            if (c === u) {
              f = !0, u = n, e = a;
              break;
            }
            c = c.sibling;
          }
          if (!f) throw Error(s(189));
        }
      }
      if (e.alternate !== u) throw Error(s(190));
    }
    if (e.tag !== 3) throw Error(s(188));
    return e.stateNode.current === e ? l : t;
  }
  function U(l) {
    var t = l.tag;
    if (t === 5 || t === 26 || t === 27 || t === 6) return l;
    for (l = l.child; l !== null; ) {
      if (t = U(l), t !== null) return t;
      l = l.sibling;
    }
    return null;
  }
  function b(l, t, e, u, a, n) {
    for (; l !== null; ) {
      if ((l.tag === 5 || l.tag === 27 || l.tag === 6) && e(l, u, a, n) || (l.tag !== 22 || l.memoizedState === null) && (t || l.tag !== 5 && l.tag !== 27) && b(
        l.child,
        t,
        e,
        u,
        a,
        n
      ))
        return !0;
      l = l.sibling;
    }
    return !1;
  }
  function H(l) {
    for (l = l.return; l !== null; ) {
      if (l.tag === 3 || l.tag === 5 || l.tag === 27) return l;
      l = l.return;
    }
    return null;
  }
  function ul(l) {
    var t = !1;
    for (l = l.return; l !== null && (l.tag === 4 && (t = !0), !(l.tag === 3 || l.tag === 5 || l.tag === 27)); )
      l = l.return;
    return t;
  }
  function Yl(l) {
    var t = [null, null], e = H(l);
    return e === null || Hl(
      t,
      l,
      e.child,
      { foundSelf: !1 }
    ), t;
  }
  function Hl(l, t, e, u) {
    for (; e !== null; ) {
      if (e === t) u.foundSelf = !0;
      else if (e.tag === 5 || e.tag === 27 || e.tag === 6) {
        if (u.foundSelf) return l[1] = e, !0;
        l[0] = e;
      } else if ((e.tag !== 22 || e.memoizedState === null) && Hl(
        l,
        t,
        e.child,
        u
      ))
        return !0;
      e = e.sibling;
    }
    return !1;
  }
  function cl(l) {
    switch (l.tag) {
      case 5:
      case 27:
      case 6:
        return l.stateNode;
      case 3:
        return l.stateNode.containerInfo;
      default:
        throw Error(s(559));
    }
  }
  var kl = null, Vl = null;
  function $t(l, t, e) {
    return l === e ? !0 : l === t ? (kl = l, !0) : !1;
  }
  function Nt(l, t, e) {
    return l === e ? (Vl = l, !1) : l === t ? (Vl !== null && (kl = l), !0) : !1;
  }
  function pt(l) {
    if (l === null) return null;
    do
      l = l === null ? null : l.return;
    while (l && l.tag !== 5 && l.tag !== 27 && l.tag !== 3);
    return l || null;
  }
  function at(l, t, e) {
    for (var u = 0, a = l; a; a = e(a)) u++;
    a = 0;
    for (var n = t; n; n = e(n)) a++;
    for (; 0 < u - a; ) l = e(l), u--;
    for (; 0 < a - u; ) t = e(t), a--;
    for (; u--; ) {
      if (l === t || t !== null && l === t.alternate)
        return l;
      l = e(l), t = e(t);
    }
    return null;
  }
  var P = Object.assign, Q = Symbol.for("react.element"), Pl = Symbol.for("react.transitional.element"), Zl = Symbol.for("react.portal"), mt = Symbol.for("react.fragment"), lt = Symbol.for("react.strict_mode"), Bt = Symbol.for("react.profiler"), Ee = Symbol.for("react.consumer"), Kl = Symbol.for("react.context"), N = Symbol.for("react.forward_ref"), Z = Symbol.for("react.suspense"), K = Symbol.for("react.suspense_list"), yl = Symbol.for("react.memo"), Sl = Symbol.for("react.lazy"), Lt = Symbol.for("react.activity"), ie = Symbol.for("react.legacy_hidden"), we = Symbol.for("react.memo_cache_sentinel"), y = Symbol.for("react.view_transition"), D = Symbol.for("react.recoverable"), q = Symbol.iterator;
  function G(l) {
    return l === null || typeof l != "object" ? null : (l = q && l[q] || l["@@iterator"], typeof l == "function" ? l : null);
  }
  var $ = Symbol.for("react.client.reference");
  function ol(l) {
    if (l == null) return null;
    if (typeof l == "function")
      return l.$$typeof === $ ? null : l.displayName || l.name || null;
    if (typeof l == "string") return l;
    switch (l) {
      case mt:
        return "Fragment";
      case Bt:
        return "Profiler";
      case lt:
        return "StrictMode";
      case Z:
        return "Suspense";
      case K:
        return "SuspenseList";
      case Lt:
        return "Activity";
      case y:
        return "ViewTransition";
    }
    if (typeof l == "object")
      switch (l.$$typeof) {
        case Zl:
          return "Portal";
        case Kl:
          return l.displayName || "Context";
        case Ee:
          return (l._context.displayName || "Context") + ".Consumer";
        case N:
          var t = l.render;
          return l = l.displayName, l || (l = t.displayName || t.name || "", l = l !== "" ? "ForwardRef(" + l + ")" : "ForwardRef"), l;
        case yl:
          return t = l.displayName || null, t !== null ? t : ol(l.type) || "Memo";
        case Sl:
          t = l._payload, l = l._init;
          try {
            return ol(l(t));
          } catch {
          }
      }
    return null;
  }
  var gl = Array.isArray, p = o.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE, J = r.__DOM_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE, It = {
    pending: !1,
    data: null,
    method: null,
    action: null
  }, $u = [], Ce = -1;
  function xt(l) {
    return { current: l };
  }
  function Ol(l) {
    0 > Ce || (l.current = $u[Ce], $u[Ce] = null, Ce--);
  }
  function ll(l, t) {
    Ce++, $u[Ce] = l.current, l.current = t;
  }
  var pl = xt(null), Gl = xt(null), Te = xt(null), mu = xt(null);
  function We(l, t) {
    switch (ll(Te, t), ll(Gl, l), ll(pl, null), t.nodeType) {
      case 9:
      case 11:
        l = (l = t.documentElement) && (l = l.namespaceURI) ? pv(l) : 0;
        break;
      default:
        if (l = t.tagName, t = t.namespaceURI)
          t = pv(t), l = Bv(t, l);
        else
          switch (l) {
            case "svg":
              l = 1;
              break;
            case "math":
              l = 2;
              break;
            default:
              l = 0;
          }
    }
    Ol(pl), ll(pl, l);
  }
  function $e() {
    Ol(pl), Ol(Gl), Ol(Te);
  }
  function ba(l) {
    var t = l.memoizedState;
    t !== null && (vn._currentValue = t.memoizedState, ll(mu, l)), t = pl.current;
    var e = Bv(t, l.type);
    t !== e && (ll(Gl, l), ll(pl, e));
  }
  function yu(l) {
    Gl.current === l && (Ol(pl), Ol(Gl)), mu.current === l && (Ol(mu), vn._currentValue = It);
  }
  var Iu, gn;
  function Ae(l) {
    if (Iu === void 0)
      try {
        throw Error();
      } catch (e) {
        var t = e.stack.trim().match(/\n( *(at )?)/);
        Iu = t && t[1] || "", gn = -1 < e.stack.indexOf(`
    at`) ? " (<anonymous>)" : -1 < e.stack.indexOf("@") ? "@unknown:0:0" : "";
      }
    return `
` + Iu + l + gn;
  }
  var _a = !1;
  function za(l, t) {
    if (!l || _a) return "";
    _a = !0;
    var e = Error.prepareStackTrace;
    Error.prepareStackTrace = void 0;
    try {
      var u = {
        DetermineComponentFrameRoot: function() {
          try {
            if (t) {
              var z = function() {
                throw Error();
              };
              if (Object.defineProperty(z.prototype, "props", {
                set: function() {
                  throw Error();
                }
              }), typeof Reflect == "object" && Reflect.construct) {
                try {
                  Reflect.construct(z, []);
                } catch (R) {
                  var g = R;
                }
                Reflect.construct(l, [], z);
              } else {
                try {
                  z.call();
                } catch (R) {
                  g = R;
                }
                z = !1;
                try {
                  var T = Object.getOwnPropertyDescriptor(
                    l.prototype,
                    "props"
                  );
                  Object.defineProperty(l.prototype, "props", {
                    configurable: !0,
                    set: function() {
                      throw Error();
                    }
                  }), z = !0, new l();
                } finally {
                  z && (T !== void 0 ? Object.defineProperty(l.prototype, "props", T) : delete l.prototype.props);
                }
              }
            } else {
              try {
                throw Error();
              } catch (R) {
                g = R;
              }
              (z = l()) && typeof z.catch == "function" && z.catch(function() {
              });
            }
          } catch (R) {
            if (R && g && typeof R.stack == "string")
              return [R.stack, g.stack];
          }
          return [null, null];
        }
      };
      u.DetermineComponentFrameRoot.displayName = "DetermineComponentFrameRoot";
      var a = Object.getOwnPropertyDescriptor(
        u.DetermineComponentFrameRoot,
        "name"
      );
      a && a.configurable && Object.defineProperty(
        u.DetermineComponentFrameRoot,
        "name",
        { value: "DetermineComponentFrameRoot" }
      );
      var n = u.DetermineComponentFrameRoot(), f = n[0], c = n[1];
      if (f && c) {
        var v = f.split(`
`), S = c.split(`
`);
        for (a = u = 0; u < v.length && !v[u].includes("DetermineComponentFrameRoot"); )
          u++;
        for (; a < S.length && !S[a].includes(
          "DetermineComponentFrameRoot"
        ); )
          a++;
        if (u === v.length || a === S.length)
          for (u = v.length - 1, a = S.length - 1; 1 <= u && 0 <= a && v[u] !== S[a]; )
            a--;
        for (; 1 <= u && 0 <= a; u--, a--)
          if (v[u] !== S[a]) {
            if (u !== 1 || a !== 1)
              do
                if (u--, a--, 0 > a || v[u] !== S[a]) {
                  var A = `
` + v[u].replace(" at new ", " at ");
                  return l.displayName && A.includes("<anonymous>") && (A = A.replace("<anonymous>", l.displayName)), A;
                }
              while (1 <= u && 0 <= a);
            break;
          }
      }
    } finally {
      _a = !1, Error.prepareStackTrace = e;
    }
    return (e = l ? l.displayName || l.name : "") ? Ae(e) : "";
  }
  function hn(l, t) {
    switch (l.tag) {
      case 26:
      case 27:
      case 5:
        return Ae(l.type);
      case 16:
        return Ae("Lazy");
      case 13:
        return l.child !== t && t !== null ? Ae("Suspense Fallback") : Ae("Suspense");
      case 19:
        return Ae("SuspenseList");
      case 0:
      case 15:
        return za(l.type, !1);
      case 11:
        return za(l.type.render, !1);
      case 1:
        return za(l.type, !0);
      case 31:
        return Ae("Activity");
      case 30:
        return Ae("ViewTransition");
      default:
        return "";
    }
  }
  function Ie(l) {
    try {
      var t = "", e = null;
      do
        t += hn(l, e), e = l, l = l.return;
      while (l);
      return t;
    } catch (u) {
      return `
Error generating stack: ` + u.message + `
` + u.stack;
    }
  }
  var Ue = Object.prototype.hasOwnProperty, Oa = i.unstable_scheduleCallback, He = i.unstable_cancelCallback, pe = i.unstable_shouldYield, df = i.unstable_requestPaint, Ct = i.unstable_now, gu = i.unstable_getCurrentPriorityLevel, ku = i.unstable_ImmediatePriority, Ma = i.unstable_UserBlockingPriority, hu = i.unstable_NormalPriority, mf = i.unstable_LowPriority, Sn = i.unstable_IdlePriority, Da = i.log, yf = i.unstable_setDisableYieldValue, x = null, X = null;
  function C(l) {
    if (typeof Da == "function" && yf(l), X && typeof X.setStrictMode == "function")
      try {
        X.setStrictMode(x, l);
      } catch {
      }
  }
  var I = Math.clz32 ? Math.clz32 : dl, Nl = Math.log, Cl = Math.LN2;
  function dl(l) {
    return l >>>= 0, l === 0 ? 32 : 31 - (Nl(l) / Cl | 0) | 0;
  }
  var ql = 256, Jl = 262144, w = 4194304;
  function nl(l) {
    var t = l & 42;
    if (t !== 0) return t;
    switch (l & -l) {
      case 1:
        return 1;
      case 2:
        return 2;
      case 4:
        return 4;
      case 8:
        return 8;
      case 16:
        return 16;
      case 32:
        return 32;
      case 64:
        return 64;
      case 128:
        return 128;
      case 256:
      case 512:
      case 1024:
      case 2048:
      case 4096:
      case 8192:
      case 16384:
      case 32768:
      case 65536:
      case 131072:
        return l & -l;
      case 262144:
      case 524288:
      case 1048576:
      case 2097152:
        return l & 3932160;
      case 4194304:
      case 8388608:
      case 16777216:
      case 33554432:
        return l & 62914560;
      case 67108864:
        return 67108864;
      case 134217728:
        return 134217728;
      case 268435456:
        return 268435456;
      case 536870912:
        return 536870912;
      case 1073741824:
        return 0;
      default:
        return l;
    }
  }
  function jl(l, t, e) {
    var u = l.pendingLanes;
    if (u === 0) return 0;
    var a = 0, n = l.suspendedLanes, f = l.pingedLanes;
    l = l.warmLanes;
    var c = u & 134217727;
    return c !== 0 ? (u = c & ~n, u !== 0 ? a = nl(u) : (f &= c, f !== 0 ? a = nl(f) : e || (e = c & ~l, e !== 0 && (a = nl(e))))) : (c = u & ~n, c !== 0 ? a = nl(c) : f !== 0 ? a = nl(f) : e || (e = u & ~l, e !== 0 && (a = nl(e)))), a === 0 ? 0 : t !== 0 && t !== a && (t & n) === 0 && (n = a & -a, e = t & -t, n >= e || n === 32 && (e & 4194048) !== 0) ? t : a;
  }
  function tt(l, t) {
    return (l.pendingLanes & ~(l.suspendedLanes & ~l.pingedLanes) & t) === 0;
  }
  function Fl(l, t) {
    (t & 8) !== 0 && (t |= t & 32);
    var e = l.entangledLanes;
    if (e !== 0)
      for (l = l.entanglements, e &= t; 0 < e; ) {
        var u = 31 - I(e), a = 1 << u;
        t |= l[u], e &= ~a;
      }
    return t;
  }
  function Ll(l, t) {
    switch (l) {
      case 1:
      case 2:
      case 4:
      case 8:
      case 64:
        return t + 250;
      case 16:
      case 32:
      case 128:
      case 256:
      case 512:
      case 1024:
      case 2048:
      case 4096:
      case 8192:
      case 16384:
      case 32768:
      case 65536:
      case 131072:
      case 262144:
      case 524288:
      case 1048576:
      case 2097152:
        return t + 5e3;
      case 4194304:
      case 8388608:
      case 16777216:
      case 33554432:
        return -1;
      case 67108864:
      case 134217728:
      case 268435456:
      case 536870912:
      case 1073741824:
        return -1;
      default:
        return -1;
    }
  }
  function nt() {
    var l = w;
    return w <<= 1, (w & 62914560) === 0 && (w = 4194304), l;
  }
  function yt(l) {
    for (var t = [], e = 0; 31 > e; e++) t.push(l);
    return t;
  }
  function gt(l, t) {
    l.pendingLanes |= t, t !== 268435456 && (l.suspendedLanes = 0, l.pingedLanes = 0, l.warmLanes = 0);
  }
  function Ut(l, t, e, u, a, n) {
    var f = l.pendingLanes;
    l.pendingLanes = e, l.suspendedLanes = 0, l.pingedLanes = 0, l.warmLanes = 0, l.expiredLanes &= e, l.entangledLanes &= e, l.errorRecoveryDisabledLanes &= e, l.shellSuspendCounter = 0;
    var c = l.entanglements, v = l.expirationTimes, S = l.hiddenUpdates;
    for (e = f & ~e; 0 < e; ) {
      var A = 31 - I(e), z = 1 << A;
      c[A] = 0, v[A] = -1;
      var g = S[A];
      if (g !== null)
        for (S[A] = null, A = 0; A < g.length; A++) {
          var T = g[A];
          T !== null && (T.lane &= -536870913);
        }
      e &= ~z;
    }
    u !== 0 && ft(l, u, 0), n !== 0 && a === 0 && l.tag !== 0 && (l.suspendedLanes |= n & ~(f & ~t));
  }
  function ft(l, t, e) {
    l.pendingLanes |= t, l.suspendedLanes &= ~t;
    var u = 31 - I(t);
    l.entangledLanes |= t, l.entanglements[u] = l.entanglements[u] | 1073741824 | e & 261930;
  }
  function Qt(l, t) {
    var e = l.entangledLanes |= t;
    for (l = l.entanglements; e; ) {
      var u = 31 - I(e), a = 1 << u;
      a & t | l[u] & t && (l[u] |= t), e &= ~a;
    }
  }
  function wl(l, t) {
    var e = t & -t;
    return e = (e & 42) !== 0 ? 1 : Wl(e), (e & (l.suspendedLanes | t)) !== 0 ? 0 : e;
  }
  function Wl(l) {
    switch (l) {
      case 2:
        l = 1;
        break;
      case 8:
        l = 4;
        break;
      case 32:
        l = 16;
        break;
      case 256:
      case 512:
      case 1024:
      case 2048:
      case 4096:
      case 8192:
      case 16384:
      case 32768:
      case 65536:
      case 131072:
      case 262144:
      case 524288:
      case 1048576:
      case 2097152:
      case 4194304:
      case 8388608:
      case 16777216:
      case 33554432:
        l = 128;
        break;
      case 268435456:
        l = 134217728;
        break;
      default:
        l = 0;
    }
    return l;
  }
  function kt(l) {
    return l &= -l, 2 < l ? 8 < l ? (l & 134217727) !== 0 ? 32 : 268435456 : 8 : 2;
  }
  function ce() {
    var l = J.p;
    return l !== 0 ? l : (l = window.event, l === void 0 ? 32 : h1(l.type));
  }
  function Vt(l, t) {
    var e = J.p;
    try {
      return J.p = l, t();
    } finally {
      J.p = e;
    }
  }
  var it = Math.random().toString(36).slice(2), ml = "__reactFiber$" + it, El = "__reactProps$" + it, et = "__reactContainer$" + it, Ml = "__reactEvents$" + it, At = "__reactListeners$" + it, Be = "__reactHandles$" + it, Su = "__reactResources$" + it, xe = "__reactMarker$" + it, be = "__reactLoad$" + it;
  function _e(l) {
    delete l[ml], delete l[El], delete l[At], delete l[Be];
  }
  function ke(l) {
    var t;
    if (t = l[ml]) return t;
    for (var e = l.parentNode; e; ) {
      if (t = e[et] || e[ml]) {
        if (e = t.alternate, t.child !== null || e !== null && e.child !== null)
          for (l = Iv(l); l !== null; ) {
            if (e = l[ml]) return e;
            l = Iv(l);
          }
        return t;
      }
      l = e, e = l.parentNode;
    }
    return null;
  }
  function Eu(l) {
    if (l = l[ml] || l[et]) {
      var t = l.tag;
      if (t === 5 || t === 6 || t === 13 || t === 31 || t === 26 || t === 27 || t === 3)
        return l;
    }
    return null;
  }
  function Pu(l) {
    var t = l.tag;
    if (t === 5 || t === 26 || t === 27 || t === 6) return l.stateNode;
    throw Error(s(33));
  }
  function Tu(l) {
    var t = l[Su];
    return t || (t = l[Su] = { hoistableStyles: /* @__PURE__ */ new Map(), hoistableScripts: /* @__PURE__ */ new Map() }), t;
  }
  function ct(l) {
    l[xe] = !0;
  }
  function gf(l) {
    l[be] = void 0;
  }
  var En = /* @__PURE__ */ new Set(), hf = {};
  function oe(l, t) {
    Pe(l, t), Pe(l + "Capture", t);
  }
  function Pe(l, t) {
    for (hf[l] = t, l = 0; l < t.length; l++)
      En.add(t[l]);
  }
  var la = RegExp(
    "^[:A-Z_a-z\\u00C0-\\u00D6\\u00D8-\\u00F6\\u00F8-\\u02FF\\u0370-\\u037D\\u037F-\\u1FFF\\u200C-\\u200D\\u2070-\\u218F\\u2C00-\\u2FEF\\u3001-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFFD][:A-Z_a-z\\u00C0-\\u00D6\\u00D8-\\u00F6\\u00F8-\\u02FF\\u0370-\\u037D\\u037F-\\u1FFF\\u200C-\\u200D\\u2070-\\u218F\\u2C00-\\u2FEF\\u3001-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFFD\\-.0-9\\u00B7\\u0300-\\u036F\\u203F-\\u2040]*$"
  ), ta = {}, Ra = {};
  function Tn(l) {
    return Ue.call(Ra, l) ? !0 : Ue.call(ta, l) ? !1 : la.test(l) ? Ra[l] = !0 : (ta[l] = !0, !1);
  }
  var sl = !1;
  function bt() {
    var l = sl;
    return sl = !1, l;
  }
  function Sf(l, t, e) {
    if (Tn(t))
      if (e === null) l.removeAttribute(t);
      else {
        switch (typeof e) {
          case "undefined":
          case "function":
          case "symbol":
            l.removeAttribute(t);
            return;
          case "boolean":
            var u = t.toLowerCase().slice(0, 5);
            if (u !== "data-" && u !== "aria-") {
              l.removeAttribute(t);
              return;
            }
        }
        l.setAttribute(t, e);
      }
  }
  function Ef(l, t, e) {
    if (e === null) l.removeAttribute(t);
    else {
      switch (typeof e) {
        case "undefined":
        case "function":
        case "symbol":
        case "boolean":
          l.removeAttribute(t);
          return;
      }
      l.setAttribute(t, e);
    }
  }
  function lu(l, t, e, u) {
    if (u === null) l.removeAttribute(e);
    else {
      switch (typeof u) {
        case "undefined":
        case "function":
        case "symbol":
        case "boolean":
          l.removeAttribute(e);
          return;
      }
      l.setAttributeNS(t, e, u);
    }
  }
  function Pt(l) {
    switch (typeof l) {
      case "bigint":
      case "boolean":
      case "number":
      case "string":
      case "undefined":
        return l;
      case "object":
        return l;
      default:
        return "";
    }
  }
  function To(l) {
    var t = l.type;
    return (l = l.nodeName) && l.toLowerCase() === "input" && (t === "checkbox" || t === "radio");
  }
  function X1(l, t, e) {
    var u = Object.getOwnPropertyDescriptor(
      l.constructor.prototype,
      t
    );
    if (!l.hasOwnProperty(t) && typeof u < "u" && typeof u.get == "function" && typeof u.set == "function") {
      var a = u.get, n = u.set;
      return Object.defineProperty(l, t, {
        configurable: !0,
        get: function() {
          return a.call(this);
        },
        set: function(f) {
          e = "" + f, n.call(this, f);
        }
      }), Object.defineProperty(l, t, {
        enumerable: u.enumerable
      }), {
        getValue: function() {
          return e;
        },
        setValue: function(f) {
          e = "" + f;
        },
        stopTracking: function() {
          l._valueTracker = null, delete l[t];
        }
      };
    }
  }
  function ji(l) {
    if (!l._valueTracker) {
      var t = To(l) ? "checked" : "value";
      l._valueTracker = X1(
        l,
        t,
        "" + l[t]
      );
    }
  }
  function Ao(l) {
    if (!l) return !1;
    var t = l._valueTracker;
    if (!t) return !0;
    var e = t.getValue(), u = "";
    return l && (u = To(l) ? l.checked ? "true" : "false" : l.value), l = u, l !== e ? (t.setValue(l), !0) : !1;
  }
  var j1 = /[\n"\\]/g;
  function se(l) {
    return l.replace(
      j1,
      function(t) {
        return "\\" + t.charCodeAt(0).toString(16) + " ";
      }
    );
  }
  function Li(l, t, e, u, a, n, f, c) {
    l.name = "", f != null && typeof f != "function" && typeof f != "symbol" && typeof f != "boolean" ? l.type = f : l.removeAttribute("type"), t != null ? f === "number" ? (t === 0 && l.value === "" || l.value != t) && (l.value = "" + Pt(t)) : l.value !== "" + Pt(t) && (l.value = "" + Pt(t)) : f !== "submit" && f !== "reset" || l.removeAttribute("value"), t != null ? f === "number" && l.value == t ? Qi(l, Pt(l.value)) : Qi(l, Pt(t)) : e != null ? Qi(l, Pt(e)) : u != null && l.removeAttribute("value"), a == null && n != null && (l.defaultChecked = !!n), a != null && (l.checked = a && typeof a != "function" && typeof a != "symbol"), c != null && typeof c != "function" && typeof c != "symbol" && typeof c != "boolean" ? l.name = "" + Pt(c) : l.removeAttribute("name");
  }
  function bo(l, t, e, u, a, n, f, c) {
    if (n != null && typeof n != "function" && typeof n != "symbol" && typeof n != "boolean" && (l.type = n), t != null || e != null) {
      if (!(n !== "submit" && n !== "reset" || t != null)) {
        ji(l);
        return;
      }
      e = e != null ? "" + Pt(e) : "", t = t != null ? "" + Pt(t) : e, c || t === l.value || (l.value = t), l.defaultValue = t;
    }
    u = u ?? a, u = typeof u != "function" && typeof u != "symbol" && !!u, l.checked = c ? l.checked : !!u, l.defaultChecked = !!u, f != null && typeof f != "function" && typeof f != "symbol" && typeof f != "boolean" && (l.name = f), ji(l);
  }
  function Qi(l, t) {
    l.defaultValue !== "" + t && (l.defaultValue = "" + t);
  }
  function Na(l, t, e, u) {
    if (l = l.options, t) {
      t = {};
      for (var a = 0; a < e.length; a++)
        t["$" + e[a]] = !0;
      for (e = 0; e < l.length; e++)
        a = t.hasOwnProperty("$" + l[e].value), l[e].selected !== a && (l[e].selected = a), a && u && (l[e].defaultSelected = !0);
    } else {
      for (e = "" + Pt(e), t = null, a = 0; a < l.length; a++) {
        if (l[a].value === e) {
          l[a].selected = !0, u && (l[a].defaultSelected = !0);
          return;
        }
        t !== null || l[a].disabled || (t = l[a]);
      }
      t !== null && (t.selected = !0);
    }
  }
  function _o(l, t, e) {
    if (t != null && (t = "" + Pt(t), t !== l.value && (l.value = t), e == null)) {
      l.defaultValue !== t && (l.defaultValue = t);
      return;
    }
    l.defaultValue = e != null ? "" + Pt(e) : "";
  }
  function zo(l, t, e, u) {
    if (t == null) {
      if (u != null) {
        if (e != null) throw Error(s(92));
        if (gl(u)) {
          if (1 < u.length) throw Error(s(93));
          u = u[0];
        }
        e = u;
      }
      e == null && (e = ""), t = e;
    }
    e = Pt(t), l.defaultValue = e, u = l.textContent, u === e && u !== "" && u !== null && (l.value = u), ji(l);
  }
  function Ca(l, t) {
    if (t) {
      var e = l.firstChild;
      if (e && e === l.lastChild && e.nodeType === 3) {
        e.nodeValue = t;
        return;
      }
    }
    l.textContent = t;
  }
  var L1 = new Set(
    "animationIterationCount aspectRatio borderImageOutset borderImageSlice borderImageWidth boxFlex boxFlexGroup boxOrdinalGroup columnCount columns flex flexGrow flexPositive flexShrink flexNegative flexOrder gridArea gridRow gridRowEnd gridRowSpan gridRowStart gridColumn gridColumnEnd gridColumnSpan gridColumnStart fontWeight lineClamp lineHeight opacity order orphans scale tabSize widows zIndex zoom fillOpacity floodOpacity stopOpacity strokeDasharray strokeDashoffset strokeMiterlimit strokeOpacity strokeWidth MozAnimationIterationCount MozBoxFlex MozBoxFlexGroup MozLineClamp msAnimationIterationCount msFlex msZoom msFlexGrow msFlexNegative msFlexOrder msFlexPositive msFlexShrink msGridColumn msGridColumnSpan msGridRow msGridRowSpan WebkitAnimationIterationCount WebkitBoxFlex WebKitBoxFlexGroup WebkitBoxOrdinalGroup WebkitColumnCount WebkitColumns WebkitFlex WebkitFlexGrow WebkitFlexPositive WebkitFlexShrink WebkitLineClamp".split(
      " "
    )
  );
  function Oo(l, t, e) {
    var u = t.indexOf("--") === 0;
    e == null || typeof e == "boolean" || e === "" ? u ? l.setProperty(t, "") : t === "float" ? l.cssFloat = "" : l[t] = "" : u ? l.setProperty(t, e) : typeof e != "number" || e === 0 || L1.has(t) ? t === "float" ? l.cssFloat = e : l[t] = ("" + e).trim() : l[t] = e + "px";
  }
  function Mo(l, t, e) {
    if (t != null && typeof t != "object")
      throw Error(s(62));
    if (l = l.style, e != null) {
      for (var u in e)
        !e.hasOwnProperty(u) || t != null && t.hasOwnProperty(u) || (u.indexOf("--") === 0 ? l.setProperty(u, "") : u === "float" ? l.cssFloat = "" : l[u] = "", sl = !0);
      for (var a in t)
        u = t[a], t.hasOwnProperty(a) && e[a] !== u && (Oo(l, a, u), sl = !0);
    } else
      for (var n in t)
        t.hasOwnProperty(n) && Oo(l, n, t[n]);
  }
  function Vi(l) {
    if (l.indexOf("-") === -1) return !1;
    switch (l) {
      case "annotation-xml":
      case "color-profile":
      case "font-face":
      case "font-face-src":
      case "font-face-uri":
      case "font-face-format":
      case "font-face-name":
      case "missing-glyph":
        return !1;
      default:
        return !0;
    }
  }
  var Q1 = /* @__PURE__ */ new Map([
    ["acceptCharset", "accept-charset"],
    ["htmlFor", "for"],
    ["httpEquiv", "http-equiv"],
    ["crossOrigin", "crossorigin"],
    ["accentHeight", "accent-height"],
    ["alignmentBaseline", "alignment-baseline"],
    ["arabicForm", "arabic-form"],
    ["baselineShift", "baseline-shift"],
    ["capHeight", "cap-height"],
    ["clipPath", "clip-path"],
    ["clipRule", "clip-rule"],
    ["colorInterpolation", "color-interpolation"],
    ["colorInterpolationFilters", "color-interpolation-filters"],
    ["colorProfile", "color-profile"],
    ["colorRendering", "color-rendering"],
    ["dominantBaseline", "dominant-baseline"],
    ["enableBackground", "enable-background"],
    ["fillOpacity", "fill-opacity"],
    ["fillRule", "fill-rule"],
    ["floodColor", "flood-color"],
    ["floodOpacity", "flood-opacity"],
    ["fontFamily", "font-family"],
    ["fontSize", "font-size"],
    ["fontSizeAdjust", "font-size-adjust"],
    ["fontStretch", "font-stretch"],
    ["fontStyle", "font-style"],
    ["fontVariant", "font-variant"],
    ["fontWeight", "font-weight"],
    ["glyphName", "glyph-name"],
    ["glyphOrientationHorizontal", "glyph-orientation-horizontal"],
    ["glyphOrientationVertical", "glyph-orientation-vertical"],
    ["horizAdvX", "horiz-adv-x"],
    ["horizOriginX", "horiz-origin-x"],
    ["imageRendering", "image-rendering"],
    ["letterSpacing", "letter-spacing"],
    ["lightingColor", "lighting-color"],
    ["markerEnd", "marker-end"],
    ["markerMid", "marker-mid"],
    ["markerStart", "marker-start"],
    ["maskType", "mask-type"],
    ["overlinePosition", "overline-position"],
    ["overlineThickness", "overline-thickness"],
    ["paintOrder", "paint-order"],
    ["panose-1", "panose-1"],
    ["pointerEvents", "pointer-events"],
    ["renderingIntent", "rendering-intent"],
    ["shapeRendering", "shape-rendering"],
    ["stopColor", "stop-color"],
    ["stopOpacity", "stop-opacity"],
    ["strikethroughPosition", "strikethrough-position"],
    ["strikethroughThickness", "strikethrough-thickness"],
    ["strokeDasharray", "stroke-dasharray"],
    ["strokeDashoffset", "stroke-dashoffset"],
    ["strokeLinecap", "stroke-linecap"],
    ["strokeLinejoin", "stroke-linejoin"],
    ["strokeMiterlimit", "stroke-miterlimit"],
    ["strokeOpacity", "stroke-opacity"],
    ["strokeWidth", "stroke-width"],
    ["textAnchor", "text-anchor"],
    ["textDecoration", "text-decoration"],
    ["textRendering", "text-rendering"],
    ["transformOrigin", "transform-origin"],
    ["underlinePosition", "underline-position"],
    ["underlineThickness", "underline-thickness"],
    ["unicodeBidi", "unicode-bidi"],
    ["unicodeRange", "unicode-range"],
    ["unitsPerEm", "units-per-em"],
    ["vAlphabetic", "v-alphabetic"],
    ["vHanging", "v-hanging"],
    ["vIdeographic", "v-ideographic"],
    ["vMathematical", "v-mathematical"],
    ["vectorEffect", "vector-effect"],
    ["vertAdvY", "vert-adv-y"],
    ["vertOriginX", "vert-origin-x"],
    ["vertOriginY", "vert-origin-y"],
    ["wordSpacing", "word-spacing"],
    ["writingMode", "writing-mode"],
    ["xmlnsXlink", "xmlns:xlink"],
    ["xHeight", "x-height"]
  ]), V1 = /^[\u0000-\u001F ]*j[\r\n\t]*a[\r\n\t]*v[\r\n\t]*a[\r\n\t]*s[\r\n\t]*c[\r\n\t]*r[\r\n\t]*i[\r\n\t]*p[\r\n\t]*t[\r\n\t]*:/i;
  function Tf(l) {
    return V1.test("" + l) ? "javascript:throw new Error('React has blocked a javascript: URL as a security precaution.')" : l;
  }
  function Ye() {
  }
  var Zi = null;
  function Ki(l) {
    return l = l.target || l.srcElement || window, l.correspondingUseElement && (l = l.correspondingUseElement), l.nodeType === 3 ? l.parentNode : l;
  }
  var Ua = null, Ha = null;
  function Do(l) {
    var t = Eu(l);
    if (t && (l = t.stateNode)) {
      var e = l[El] || null;
      l: switch (l = t.stateNode, t.type) {
        case "input":
          if (Li(
            l,
            e.value,
            e.defaultValue,
            e.defaultValue,
            e.checked,
            e.defaultChecked,
            e.type,
            e.name
          ), t = e.name, e.type === "radio" && t != null) {
            for (e = l; e.parentNode; ) e = e.parentNode;
            for (e = e.querySelectorAll(
              'input[name="' + se(
                "" + t
              ) + '"][type="radio"]'
            ), t = 0; t < e.length; t++) {
              var u = e[t];
              if (u !== l && u.form === l.form) {
                var a = u[El] || null;
                if (!a) throw Error(s(90));
                Li(
                  u,
                  a.value,
                  a.defaultValue,
                  a.defaultValue,
                  a.checked,
                  a.defaultChecked,
                  a.type,
                  a.name
                );
              }
            }
            for (t = 0; t < e.length; t++)
              u = e[t], u.form === l.form && Ao(u);
          }
          break l;
        case "textarea":
          _o(l, e.value, e.defaultValue);
          break l;
        case "select":
          t = e.value, t != null && Na(l, !!e.multiple, t, !1);
      }
    }
  }
  var Ji = !1;
  function Ro(l, t, e) {
    if (Ji) return l(t, e);
    Ji = !0;
    try {
      var u = l(t);
      return u;
    } finally {
      if (Ji = !1, (Ua !== null || Ha !== null) && (Ti(), Ua && (t = Ua, l = Ha, Ha = Ua = null, Do(t), l)))
        for (t = 0; t < l.length; t++) Do(l[t]);
    }
  }
  function An(l, t) {
    var e = l.stateNode;
    if (e === null) return null;
    var u = e[El] || null;
    if (u === null) return null;
    e = u[t];
    l: switch (t) {
      case "onClick":
      case "onClickCapture":
      case "onDoubleClick":
      case "onDoubleClickCapture":
      case "onMouseDown":
      case "onMouseDownCapture":
      case "onMouseMove":
      case "onMouseMoveCapture":
      case "onMouseUp":
      case "onMouseUpCapture":
      case "onMouseEnter":
        (u = !u.disabled) || (l = l.type, u = !(l === "button" || l === "input" || l === "select" || l === "textarea")), l = !u;
        break l;
      default:
        l = !1;
    }
    if (l) return null;
    if (e && typeof e != "function")
      throw Error(
        s(231, t, typeof e)
      );
    return e;
  }
  var tu = !(typeof window > "u" || typeof window.document > "u" || typeof window.document.createElement > "u"), Fi = !1;
  if (tu)
    try {
      var bn = {};
      Object.defineProperty(bn, "passive", {
        get: function() {
          Fi = !0;
        }
      }), window.addEventListener("test", bn, bn), window.removeEventListener("test", bn, bn);
    } catch {
      Fi = !1;
    }
  var Au = null, wi = null, Af = null;
  function No() {
    if (Af) return Af;
    var l, t = wi, e = t.length, u, a = "value" in Au ? Au.value : Au.textContent, n = a.length;
    for (l = 0; l < e && t[l] === a[l]; l++) ;
    var f = e - l;
    for (u = 1; u <= f && t[e - u] === a[n - u]; u++) ;
    return Af = a.slice(l, 1 < u ? 1 - u : void 0);
  }
  function bf(l) {
    var t = l.keyCode;
    return "charCode" in l ? (l = l.charCode, l === 0 && t === 13 && (l = 13)) : l = t, l === 10 && (l = 13), 32 <= l || l === 13 ? l : 0;
  }
  function _f() {
    return !0;
  }
  function Co() {
    return !1;
  }
  function Yt(l) {
    function t(e, u, a, n, f) {
      this._reactName = e, this._targetInst = a, this.type = u, this.nativeEvent = n, this.target = f, this.currentTarget = null;
      for (var c in l)
        l.hasOwnProperty(c) && (e = l[c], this[c] = e ? e(n) : n[c]);
      return this.isDefaultPrevented = (n.defaultPrevented != null ? n.defaultPrevented : n.returnValue === !1) ? _f : Co, this.isPropagationStopped = Co, this;
    }
    return P(t.prototype, {
      preventDefault: function() {
        this.defaultPrevented = !0;
        var e = this.nativeEvent;
        e && (e.preventDefault ? e.preventDefault() : typeof e.returnValue != "unknown" && (e.returnValue = !1), this.isDefaultPrevented = _f);
      },
      stopPropagation: function() {
        var e = this.nativeEvent;
        e && (e.stopPropagation ? e.stopPropagation() : typeof e.cancelBubble != "unknown" && (e.cancelBubble = !0), this.isPropagationStopped = _f);
      },
      persist: function() {
      },
      isPersistent: _f
    }), t;
  }
  var bu = {
    eventPhase: 0,
    bubbles: 0,
    cancelable: 0,
    timeStamp: function(l) {
      return l.timeStamp || Date.now();
    },
    defaultPrevented: 0,
    isTrusted: 0
  }, zf = Yt(bu), _n = P({}, bu, { view: 0, detail: 0 }), Z1 = Yt(_n), Wi, $i, zn, Of = P({}, _n, {
    screenX: 0,
    screenY: 0,
    clientX: 0,
    clientY: 0,
    pageX: 0,
    pageY: 0,
    ctrlKey: 0,
    shiftKey: 0,
    altKey: 0,
    metaKey: 0,
    getModifierState: ki,
    button: 0,
    buttons: 0,
    relatedTarget: function(l) {
      return l.relatedTarget === void 0 ? l.fromElement === l.srcElement ? l.toElement : l.fromElement : l.relatedTarget;
    },
    movementX: function(l) {
      return "movementX" in l ? l.movementX : (l !== zn && (zn && l.type === "mousemove" ? (Wi = l.screenX - zn.screenX, $i = l.screenY - zn.screenY) : $i = Wi = 0, zn = l), Wi);
    },
    movementY: function(l) {
      return "movementY" in l ? l.movementY : $i;
    }
  }), Uo = Yt(Of), K1 = P({}, Of, { dataTransfer: 0 }), J1 = Yt(K1), F1 = P({}, _n, { relatedTarget: 0 }), Ii = Yt(F1), w1 = P({}, bu, {
    animationName: 0,
    elapsedTime: 0,
    pseudoElement: 0
  }), W1 = Yt(w1), $1 = P({}, bu, {
    clipboardData: function(l) {
      return "clipboardData" in l ? l.clipboardData : window.clipboardData;
    }
  }), I1 = Yt($1), k1 = P({}, bu, { data: 0 }), Ho = Yt(k1), P1 = {
    Esc: "Escape",
    Spacebar: " ",
    Left: "ArrowLeft",
    Up: "ArrowUp",
    Right: "ArrowRight",
    Down: "ArrowDown",
    Del: "Delete",
    Win: "OS",
    Menu: "ContextMenu",
    Apps: "ContextMenu",
    Scroll: "ScrollLock",
    MozPrintableKey: "Unidentified"
  }, ld = {
    8: "Backspace",
    9: "Tab",
    12: "Clear",
    13: "Enter",
    16: "Shift",
    17: "Control",
    18: "Alt",
    19: "Pause",
    20: "CapsLock",
    27: "Escape",
    32: " ",
    33: "PageUp",
    34: "PageDown",
    35: "End",
    36: "Home",
    37: "ArrowLeft",
    38: "ArrowUp",
    39: "ArrowRight",
    40: "ArrowDown",
    45: "Insert",
    46: "Delete",
    112: "F1",
    113: "F2",
    114: "F3",
    115: "F4",
    116: "F5",
    117: "F6",
    118: "F7",
    119: "F8",
    120: "F9",
    121: "F10",
    122: "F11",
    123: "F12",
    144: "NumLock",
    145: "ScrollLock",
    224: "Meta"
  }, td = {
    Alt: "altKey",
    Control: "ctrlKey",
    Meta: "metaKey",
    Shift: "shiftKey"
  };
  function ed(l) {
    var t = this.nativeEvent;
    return t.getModifierState ? t.getModifierState(l) : (l = td[l]) ? !!t[l] : !1;
  }
  function ki() {
    return ed;
  }
  var ud = P({}, _n, {
    key: function(l) {
      if (l.key) {
        var t = P1[l.key] || l.key;
        if (t !== "Unidentified") return t;
      }
      return l.type === "keypress" ? (l = bf(l), l === 13 ? "Enter" : String.fromCharCode(l)) : l.type === "keydown" || l.type === "keyup" ? ld[l.keyCode] || "Unidentified" : "";
    },
    code: 0,
    location: 0,
    ctrlKey: 0,
    shiftKey: 0,
    altKey: 0,
    metaKey: 0,
    repeat: 0,
    locale: 0,
    getModifierState: ki,
    charCode: function(l) {
      return l.type === "keypress" ? bf(l) : 0;
    },
    keyCode: function(l) {
      return l.type === "keydown" || l.type === "keyup" ? l.keyCode : 0;
    },
    which: function(l) {
      return l.type === "keypress" ? bf(l) : l.type === "keydown" || l.type === "keyup" ? l.keyCode : 0;
    }
  }), ad = Yt(ud), nd = P({}, Of, {
    pointerId: 0,
    width: 0,
    height: 0,
    pressure: 0,
    tangentialPressure: 0,
    tiltX: 0,
    tiltY: 0,
    twist: 0,
    pointerType: 0,
    isPrimary: 0
  }), po = Yt(nd), fd = P({}, bu, { submitter: 0 }), id = Yt(fd), cd = P({}, _n, {
    touches: 0,
    targetTouches: 0,
    changedTouches: 0,
    altKey: 0,
    metaKey: 0,
    ctrlKey: 0,
    shiftKey: 0,
    getModifierState: ki
  }), od = Yt(cd), sd = P({}, bu, {
    propertyName: 0,
    elapsedTime: 0,
    pseudoElement: 0
  }), rd = Yt(sd), vd = P({}, Of, {
    deltaX: function(l) {
      return "deltaX" in l ? l.deltaX : "wheelDeltaX" in l ? -l.wheelDeltaX : 0;
    },
    deltaY: function(l) {
      return "deltaY" in l ? l.deltaY : "wheelDeltaY" in l ? -l.wheelDeltaY : "wheelDelta" in l ? -l.wheelDelta : 0;
    },
    deltaZ: 0,
    deltaMode: 0
  }), dd = Yt(vd), md = P({}, bu, {
    newState: 0,
    oldState: 0,
    source: 0
  }), yd = Yt(md), gd = [9, 13, 27, 32], Pi = tu && "CompositionEvent" in window, On = null;
  tu && "documentMode" in document && (On = document.documentMode);
  var hd = tu && "TextEvent" in window && !On, Bo = tu && (!Pi || On && 8 < On && 11 >= On), xo = " ", Yo = !1;
  function qo(l, t) {
    switch (l) {
      case "keyup":
        return gd.indexOf(t.keyCode) !== -1;
      case "keydown":
        return t.keyCode !== 229;
      case "keypress":
      case "mousedown":
      case "focusout":
        return !0;
      default:
        return !1;
    }
  }
  function Go(l) {
    return l = l.detail, typeof l == "object" && "data" in l ? l.data : null;
  }
  var pa = !1;
  function Sd(l, t) {
    switch (l) {
      case "compositionend":
        return Go(t);
      case "keypress":
        return t.which !== 32 ? null : (Yo = !0, xo);
      case "textInput":
        return l = t.data, l === xo && Yo ? null : l;
      default:
        return null;
    }
  }
  function Ed(l, t) {
    if (pa)
      return l === "compositionend" || !Pi && qo(l, t) ? (l = No(), Af = wi = Au = null, pa = !1, l) : null;
    switch (l) {
      case "paste":
        return null;
      case "keypress":
        if (!(t.ctrlKey || t.altKey || t.metaKey) || t.ctrlKey && t.altKey) {
          if (t.char && 1 < t.char.length)
            return t.char;
          if (t.which) return String.fromCharCode(t.which);
        }
        return null;
      case "compositionend":
        return Bo && t.locale !== "ko" ? null : t.data;
      default:
        return null;
    }
  }
  var Td = {
    color: !0,
    date: !0,
    datetime: !0,
    "datetime-local": !0,
    email: !0,
    month: !0,
    number: !0,
    password: !0,
    range: !0,
    search: !0,
    tel: !0,
    text: !0,
    time: !0,
    url: !0,
    week: !0
  };
  function Xo(l) {
    var t = l && l.nodeName && l.nodeName.toLowerCase();
    return t === "input" ? !!Td[l.type] : t === "textarea";
  }
  function jo(l, t, e, u) {
    Ua ? Ha ? Ha.push(u) : Ha = [u] : Ua = u, t = Mi(t, "onChange"), 0 < t.length && (e = new zf(
      "onChange",
      "change",
      null,
      e,
      u
    ), l.push({ event: e, listeners: t }));
  }
  var Mn = null, Dn = null;
  function Ad(l) {
    Dv(l, 0);
  }
  function Mf(l) {
    var t = Pu(l);
    if (Ao(t)) return l;
  }
  function Lo(l, t) {
    if (l === "change") return t;
  }
  var Qo = !1;
  if (tu) {
    var lc;
    if (tu) {
      var tc = "oninput" in document;
      if (!tc) {
        var Vo = document.createElement("div");
        Vo.setAttribute("oninput", "return;"), tc = typeof Vo.oninput == "function";
      }
      lc = tc;
    } else lc = !1;
    Qo = lc && (!document.documentMode || 9 < document.documentMode);
  }
  function Zo() {
    Mn && (Mn.detachEvent("onpropertychange", Ko), Dn = Mn = null);
  }
  function Ko(l) {
    if (l.propertyName === "value" && Mf(Dn)) {
      var t = [];
      jo(
        t,
        Dn,
        l,
        Ki(l)
      ), Ro(Ad, t);
    }
  }
  function bd(l, t, e) {
    l === "focusin" ? (Zo(), Mn = t, Dn = e, Mn.attachEvent("onpropertychange", Ko)) : l === "focusout" && Zo();
  }
  function _d(l) {
    if (l === "selectionchange" || l === "keyup" || l === "keydown")
      return Mf(Dn);
  }
  function zd(l, t) {
    if (l === "click") return Mf(t);
  }
  function Od(l, t) {
    if (l === "input" || l === "change")
      return Mf(t);
  }
  function Md(l, t) {
    return l === t && (l !== 0 || 1 / l === 1 / t) || l !== l && t !== t;
  }
  var le = typeof Object.is == "function" ? Object.is : Md;
  function Rn(l, t) {
    if (le(l, t)) return !0;
    if (typeof l != "object" || l === null || typeof t != "object" || t === null)
      return !1;
    var e = Object.keys(l), u = Object.keys(t);
    if (e.length !== u.length) return !1;
    for (u = 0; u < e.length; u++) {
      var a = e[u];
      if (!Ue.call(t, a) || !le(l[a], t[a]))
        return !1;
    }
    return !0;
  }
  function ec(l) {
    if (l = l || (typeof document < "u" ? document : void 0), typeof l > "u") return null;
    try {
      return l.activeElement || l.body;
    } catch {
      return l.body;
    }
  }
  function Jo(l) {
    for (; l && l.firstChild; ) l = l.firstChild;
    return l;
  }
  function Fo(l, t) {
    var e = Jo(l);
    l = 0;
    for (var u; e; ) {
      if (e.nodeType === 3) {
        if (u = l + e.textContent.length, l <= t && u >= t)
          return { node: e, offset: t - l };
        l = u;
      }
      l: {
        for (; e; ) {
          if (e.nextSibling) {
            e = e.nextSibling;
            break l;
          }
          e = e.parentNode;
        }
        e = void 0;
      }
      e = Jo(e);
    }
  }
  function wo(l, t) {
    return l && t ? l === t ? !0 : l && l.nodeType === 3 ? !1 : t && t.nodeType === 3 ? wo(l, t.parentNode) : "contains" in l ? l.contains(t) : l.compareDocumentPosition ? !!(l.compareDocumentPosition(t) & 16) : !1 : !1;
  }
  function Wo(l) {
    l = l != null && l.ownerDocument != null && l.ownerDocument.defaultView != null ? l.ownerDocument.defaultView : window;
    for (var t = ec(l.document); t instanceof l.HTMLIFrameElement; ) {
      try {
        var e = typeof t.contentWindow.location.href == "string";
      } catch {
        e = !1;
      }
      if (e) l = t.contentWindow;
      else break;
      t = ec(l.document);
    }
    return t;
  }
  function uc(l) {
    var t = l && l.nodeName && l.nodeName.toLowerCase();
    return t && (t === "input" && (l.type === "text" || l.type === "search" || l.type === "tel" || l.type === "url" || l.type === "password") || t === "textarea" || l.contentEditable === "true");
  }
  var Dd = tu && "documentMode" in document && 11 >= document.documentMode, Ba = null, ac = null, Nn = null, nc = !1;
  function $o(l, t, e) {
    var u = e.window === e ? e.document : e.nodeType === 9 ? e : e.ownerDocument;
    nc || Ba == null || Ba !== ec(u) || (u = Ba, "selectionStart" in u && uc(u) ? u = { start: u.selectionStart, end: u.selectionEnd } : (u = (u.ownerDocument && u.ownerDocument.defaultView || window).getSelection(), u = {
      anchorNode: u.anchorNode,
      anchorOffset: u.anchorOffset,
      focusNode: u.focusNode,
      focusOffset: u.focusOffset
    }), Nn && Rn(Nn, u) || (Nn = u, u = Mi(ac, "onSelect"), 0 < u.length && (t = new zf(
      "onSelect",
      "select",
      null,
      t,
      e
    ), l.push({ event: t, listeners: u }), t.target = Ba)));
  }
  function ea(l, t) {
    var e = {};
    return e[l.toLowerCase()] = t.toLowerCase(), e["Webkit" + l] = "webkit" + t, e["Moz" + l] = "moz" + t, e;
  }
  var xa = {
    animationend: ea("Animation", "AnimationEnd"),
    animationiteration: ea("Animation", "AnimationIteration"),
    animationstart: ea("Animation", "AnimationStart"),
    transitionrun: ea("Transition", "TransitionRun"),
    transitionstart: ea("Transition", "TransitionStart"),
    transitioncancel: ea("Transition", "TransitionCancel"),
    transitionend: ea("Transition", "TransitionEnd")
  }, fc = {}, Io = {};
  tu && (Io = document.createElement("div").style, "AnimationEvent" in window || (delete xa.animationend.animation, delete xa.animationiteration.animation, delete xa.animationstart.animation), "TransitionEvent" in window || delete xa.transitionend.transition);
  function ua(l) {
    if (fc[l]) return fc[l];
    if (!xa[l]) return l;
    var t = xa[l], e;
    for (e in t)
      if (t.hasOwnProperty(e) && e in Io)
        return fc[l] = t[e];
    return l;
  }
  var ko = ua("animationend"), Po = ua("animationiteration"), ls = ua("animationstart"), Rd = ua("transitionrun"), Nd = ua("transitionstart"), Cd = ua("transitioncancel"), ts = ua("transitionend"), es = /* @__PURE__ */ new Map(), ic = "abort auxClick beforeToggle cancel canPlay canPlayThrough click close contextMenu copy cut drag dragEnd dragEnter dragExit dragLeave dragOver dragStart drop durationChange emptied encrypted ended error fullscreenChange fullscreenError gotPointerCapture input invalid keyDown keyPress keyUp load loadedData loadedMetadata loadStart lostPointerCapture mouseDown mouseMove mouseOut mouseOver mouseUp paste pause play playing pointerCancel pointerDown pointerMove pointerOut pointerOver pointerUp progress rateChange reset resize seeked seeking stalled submit suspend timeUpdate touchCancel touchEnd touchStart volumeChange scroll toggle touchMove waiting wheel".split(
    " "
  );
  ic.push("scrollEnd");
  function ze(l, t) {
    es.set(l, t), oe(t, [l]);
  }
  var Ud = 0;
  function eu(l, t) {
    if (l.name != null && l.name !== "auto") return l.name;
    if (t.autoName !== null) return t.autoName;
    l = Re.identifierPrefix;
    var e = Ud++;
    return l = "_" + l + "t_" + e.toString(32) + "_", t.autoName = l;
  }
  function us(l) {
    if (l == null || typeof l == "string")
      return l;
    var t = null, e = tn;
    if (e !== null)
      for (var u = 0; u < e.length; u++) {
        var a = l[e[u]];
        if (a != null) {
          if (a === "none") return "none";
          t = t == null ? a : t + (" " + a);
        }
      }
    return t ?? l.default;
  }
  function uu(l, t) {
    return l = us(l), t = us(t), t == null ? l === "auto" ? null : l : t === "auto" ? null : t;
  }
  var Df = typeof reportError == "function" ? reportError : function(l) {
    if (typeof window == "object" && typeof window.ErrorEvent == "function") {
      var t = new window.ErrorEvent("error", {
        bubbles: !0,
        cancelable: !0,
        message: typeof l == "object" && l !== null && typeof l.message == "string" ? String(l.message) : String(l),
        error: l
      });
      if (!window.dispatchEvent(t)) return;
    } else if (typeof process == "object" && typeof process.emit == "function") {
      process.emit("uncaughtException", l);
      return;
    }
    console.error(l);
  }, re = [], Ya = 0, cc = 0;
  function Rf() {
    for (var l = Ya, t = cc = Ya = 0; t < l; ) {
      var e = re[t];
      re[t++] = null;
      var u = re[t];
      re[t++] = null;
      var a = re[t];
      re[t++] = null;
      var n = re[t];
      if (re[t++] = null, u !== null && a !== null) {
        var f = u.pending;
        f === null ? a.next = a : (a.next = f.next, f.next = a), u.pending = a;
      }
      n !== 0 && as(e, a, n);
    }
  }
  function Nf(l, t, e, u) {
    re[Ya++] = l, re[Ya++] = t, re[Ya++] = e, re[Ya++] = u, cc |= u, l.lanes |= u, l = l.alternate, l !== null && (l.lanes |= u);
  }
  function oc(l, t, e, u) {
    return Nf(l, t, e, u), Cf(l);
  }
  function aa(l, t) {
    return Nf(l, null, null, t), Cf(l);
  }
  function as(l, t, e) {
    l.lanes |= e;
    var u = l.alternate;
    u !== null && (u.lanes |= e);
    for (var a = !1, n = l.return; n !== null; )
      n.childLanes |= e, u = n.alternate, u !== null && (u.childLanes |= e), n.tag === 22 && (l = n.stateNode, l === null || l._visibility & 1 || (a = !0)), l = n, n = n.return;
    return l.tag === 3 ? (n = l.stateNode, a && t !== null && (a = 31 - I(e), l = n.hiddenUpdates, u = l[a], u === null ? l[a] = [t] : u.push(t), t.lane = e | 536870912), n) : null;
  }
  function Cf(l) {
    if (50 < In)
      throw In = 0, Ei = null, Error(s(185));
    for (var t = l.return; t !== null; )
      l = t, t = l.return;
    return l.tag === 3 ? l.stateNode : null;
  }
  var qa = {};
  function Hd(l, t, e, u) {
    this.tag = l, this.key = e, this.sibling = this.child = this.return = this.stateNode = this.type = this.elementType = null, this.index = 0, this.refCleanup = this.ref = null, this.pendingProps = t, this.dependencies = this.memoizedState = this.updateQueue = this.memoizedProps = null, this.mode = u, this.subtreeFlags = this.flags = 0, this.deletions = null, this.childLanes = this.lanes = 0, this.alternate = null;
  }
  function Zt(l, t, e, u) {
    return new Hd(l, t, e, u);
  }
  function sc(l) {
    return l = l.prototype, !(!l || !l.isReactComponent);
  }
  function au(l, t) {
    var e = l.alternate;
    return e === null ? (e = Zt(
      l.tag,
      t,
      l.key,
      l.mode
    ), e.elementType = l.elementType, e.type = l.type, e.stateNode = l.stateNode, e.alternate = l, l.alternate = e) : (e.pendingProps = t, e.type = l.type, e.flags = 0, e.subtreeFlags = 0, e.deletions = null), e.flags = l.flags & 1206910976, e.childLanes = l.childLanes, e.lanes = l.lanes, e.child = l.child, e.memoizedProps = l.memoizedProps, e.memoizedState = l.memoizedState, e.updateQueue = l.updateQueue, t = l.dependencies, e.dependencies = t === null ? null : { lanes: t.lanes, firstContext: t.firstContext }, e.sibling = l.sibling, e.index = l.index, e.ref = l.ref, e.refCleanup = l.refCleanup, e;
  }
  function ns(l, t) {
    l.flags &= 1206910978;
    var e = l.alternate;
    return e === null ? (l.childLanes = 0, l.lanes = t, l.child = null, l.subtreeFlags = 0, l.memoizedProps = null, l.memoizedState = null, l.updateQueue = null, l.dependencies = null, l.stateNode = null) : (l.childLanes = e.childLanes, l.lanes = e.lanes, l.child = e.child, l.subtreeFlags = 0, l.deletions = null, l.memoizedProps = e.memoizedProps, l.memoizedState = e.memoizedState, l.updateQueue = e.updateQueue, l.type = e.type, t = e.dependencies, l.dependencies = t === null ? null : {
      lanes: t.lanes,
      firstContext: t.firstContext
    }), l;
  }
  function Uf(l, t, e, u, a, n) {
    var f = 0;
    if (u = l, typeof u == "function") sc(u) && (f = 1);
    else if (typeof u == "string")
      f = fy(
        l,
        e,
        pl.current
      ) ? 26 : l === "html" || l === "head" || l === "body" ? 27 : 5;
    else
      l: switch (u) {
        case Lt:
          return l = Zt(31, e, t, a), l.elementType = Lt, l.lanes = n, l;
        case mt:
          return na(e.children, a, n, t);
        case lt:
          f = 8, a |= 24;
          break;
        case Bt:
          return l = Zt(12, e, t, a | 2), l.elementType = Bt, l.lanes = n, l;
        case Z:
          return l = Zt(13, e, t, a), l.elementType = Z, l.lanes = n, l;
        case K:
          return l = Zt(19, e, t, a), l.elementType = K, l.lanes = n, l;
        case ie:
        case y:
          return l = a | 32, l = Zt(30, e, t, l), l.elementType = y, l.lanes = n, l.stateNode = {
            autoName: null,
            paired: null,
            clones: null,
            ref: null
          }, l;
        default:
          if (typeof u == "object" && u !== null)
            switch (u.$$typeof) {
              case Kl:
                f = 10;
                break l;
              case Ee:
                f = 9;
                break l;
              case N:
                f = 11;
                break l;
              case yl:
                f = 14;
                break l;
              case Sl:
                f = 16, u = null;
                break l;
            }
          f = 29, e = Error(
            s(130, l === null ? "null" : typeof l, "")
          ), u = null;
      }
    return t = Zt(f, e, t, a), t.elementType = l, t.type = u, t.lanes = n, t;
  }
  function na(l, t, e, u) {
    return l = Zt(7, l, u, t), l.lanes = e, l;
  }
  function rc(l, t, e) {
    return l = Zt(6, l, null, t), l.lanes = e, l;
  }
  function fs(l) {
    var t = Zt(18, null, null, 0);
    return t.stateNode = l, t;
  }
  function vc(l, t, e) {
    return t = Zt(
      4,
      l.children !== null ? l.children : [],
      l.key,
      t
    ), t.lanes = e, t.stateNode = {
      containerInfo: l.containerInfo,
      pendingChildren: null,
      implementation: l.implementation
    }, t;
  }
  var is = /* @__PURE__ */ new WeakMap();
  function ve(l, t) {
    if (typeof l == "object" && l !== null) {
      var e = is.get(l);
      return e !== void 0 ? e : (t = {
        value: l,
        source: t,
        stack: Ie(t)
      }, is.set(l, t), t);
    }
    return {
      value: l,
      source: t,
      stack: Ie(t)
    };
  }
  var Ga = [], Xa = 0, Hf = null, Cn = 0, de = [], me = 0, _u = null, qe = 1, Ge = "";
  function nu(l, t) {
    Ga[Xa++] = Cn, Ga[Xa++] = Hf, Hf = l, Cn = t;
  }
  function cs(l, t, e) {
    de[me++] = qe, de[me++] = Ge, de[me++] = _u, _u = l;
    var u = qe;
    l = Ge;
    var a = 32 - I(u) - 1;
    u &= ~(1 << a), e += 1;
    var n = 32 - I(t) + a;
    if (30 < n) {
      var f = a - a % 5;
      n = (u & (1 << f) - 1).toString(32), u >>= f, a -= f, qe = 1 << 32 - I(t) + a | e << a | u, Ge = n + l;
    } else
      qe = 1 << n | e << a | u, Ge = l;
  }
  function pf(l) {
    l.return !== null && (nu(l, 1), cs(l, 1, 0));
  }
  function dc(l) {
    for (; l === Hf; )
      Hf = Ga[--Xa], Ga[Xa] = null, Cn = Ga[--Xa], Ga[Xa] = null;
    for (; l === _u; )
      _u = de[--me], de[me] = null, Ge = de[--me], de[me] = null, qe = de[--me], de[me] = null;
  }
  function os(l, t) {
    de[me++] = qe, de[me++] = Ge, de[me++] = _u, qe = t.id, Ge = t.overflow, _u = l;
  }
  var St = null, Bl = null, al = !1, zu = null, ye = !1, mc = Error(s(519));
  function Ou(l) {
    var t = Error(
      s(
        418,
        1 < arguments.length && arguments[1] !== void 0 && arguments[1] ? "text" : "HTML",
        ""
      )
    );
    throw Un(ve(t, l)), mc;
  }
  function ss(l) {
    var t = l.stateNode, e = l.type, u = l.memoizedProps;
    switch (t[ml] = l, t[El] = u, e) {
      case "dialog":
        il("cancel", t), il("close", t);
        break;
      case "iframe":
      case "object":
      case "embed":
        il("load", t);
        break;
      case "video":
      case "audio":
        for (e = 0; e < Pn.length; e++)
          il(Pn[e], t);
        break;
      case "source":
        il("error", t);
        break;
      case "img":
      case "image":
      case "link":
        il("error", t), il("load", t);
        break;
      case "details":
        il("toggle", t);
        break;
      case "input":
        il("invalid", t), bo(
          t,
          u.value,
          u.defaultValue,
          u.checked,
          u.defaultChecked,
          u.type,
          u.name,
          !0
        );
        break;
      case "select":
        il("invalid", t);
        break;
      case "textarea":
        il("invalid", t), zo(t, u.value, u.defaultValue, u.children);
    }
    e = u.children, typeof e != "string" && typeof e != "number" && typeof e != "bigint" || t.textContent === "" + e || u.suppressHydrationWarning === !0 || Uv(t.textContent, e) ? (u.popover != null && (il("beforetoggle", t), il("toggle", t)), u.onScroll != null && il("scroll", t), u.onScrollEnd != null && il("scrollend", t), u.onClick != null && (t.onclick = Ye), t = !0) : t = !1, t || Ou(l, !0);
  }
  function Bf(l) {
    for (St = l.return; St; )
      switch (St.tag) {
        case 5:
        case 31:
        case 13:
          ye = !1;
          return;
        case 27:
        case 3:
          ye = !0;
          return;
        default:
          St = St.return;
      }
  }
  function ja(l) {
    if (l !== St) return !1;
    if (!al) return Bf(l), al = !0, !1;
    var t = l.tag, e;
    if ((e = t !== 3 && t !== 27) && ((e = t === 5) && (e = l.type, e = !(e !== "form" && e !== "button") || Z0(l.type, l.memoizedProps)), e = !e), e && Bl && Ou(l), Bf(l), t === 13) {
      if (l = l.memoizedState, l = l !== null ? l.dehydrated : null, !l) throw Error(s(317));
      Bl = $v(l);
    } else if (t === 31) {
      if (l = l.memoizedState, l = l !== null ? l.dehydrated : null, !l) throw Error(s(317));
      Bl = $v(l);
    } else
      t === 27 ? (t = Bl, Lu(l.type) ? (l = P0, P0 = null, Bl = l) : Bl = t) : Bl = St ? he(l.stateNode.nextSibling) : null;
    return !0;
  }
  function fa() {
    Bl = St = null, al = !1;
  }
  function yc() {
    var l = zu;
    return l !== null && (Ft === null ? Ft = l : Ft.push.apply(
      Ft,
      l
    ), zu = null), l;
  }
  function Un(l) {
    zu === null ? zu = [l] : zu.push(l);
  }
  var gc = xt(null), ia = null, fu = null;
  function Mu(l, t, e) {
    ll(gc, t._currentValue), t._currentValue = e;
  }
  function iu(l) {
    l._currentValue = gc.current, Ol(gc);
  }
  function xf(l, t, e) {
    for (; l !== null; ) {
      var u = l.alternate;
      if ((l.childLanes & t) !== t ? (l.childLanes |= t, u !== null && (u.childLanes |= t)) : u !== null && (u.childLanes & t) !== t && (u.childLanes |= t), l === e) break;
      l = l.return;
    }
  }
  function hc(l, t, e, u) {
    var a = l.child;
    for (a !== null && (a.return = l); a !== null; ) {
      var n = a.dependencies;
      if (n !== null) {
        var f = a.child;
        n = n.firstContext;
        l: for (; n !== null; ) {
          var c = n;
          n = a;
          for (var v = 0; v < t.length; v++)
            if (c.context === t[v]) {
              n.lanes |= e, c = n.alternate, c !== null && (c.lanes |= e), xf(
                n.return,
                e,
                l
              ), u || (f = null);
              break l;
            }
          n = c.next;
        }
      } else if (a.tag === 18) {
        if (f = a.return, f === null) throw Error(s(341));
        f.lanes |= e, n = f.alternate, n !== null && (n.lanes |= e), xf(f, e, l), f = null;
      } else
        a.tag === 13 && a.memoizedState !== null && a.memoizedState.dehydrated === null ? (a.lanes |= e, f = a.alternate, f !== null && (f.lanes |= e), xf(
          a.return,
          e,
          l
        ), f = a.child, f = f !== null ? f.sibling : null) : f = a.child;
      if (f !== null) f.return = a;
      else
        for (f = a; f !== null; ) {
          if (f === l) {
            f = null;
            break;
          }
          if (a = f.sibling, a !== null) {
            a.return = f.return, f = a;
            break;
          }
          f = f.return;
        }
      a = f;
    }
  }
  function ca(l, t, e, u) {
    l = null;
    for (var a = t, n = !1; a !== null; ) {
      if (!n) {
        if ((a.flags & 524288) !== 0) n = !0;
        else if ((a.flags & 262144) !== 0) break;
      }
      if (a.tag === 10) {
        var f = a.alternate;
        if (f === null) throw Error(s(387));
        if (f = f.memoizedProps, f !== null) {
          var c = a.type;
          le(a.pendingProps.value, f.value) || (l !== null ? l.push(c) : l = [c]);
        }
      } else if (a === mu.current) {
        if (f = a.alternate, f === null) throw Error(s(387));
        f.memoizedState.memoizedState !== a.memoizedState.memoizedState && (l !== null ? l.push(vn) : l = [vn]);
      }
      a = a.return;
    }
    return l !== null && hc(
      t,
      l,
      e,
      u
    ), t.flags |= 262144, l !== null;
  }
  function Yf(l) {
    for (l = l.firstContext; l !== null; ) {
      if (!le(
        l.context._currentValue,
        l.memoizedValue
      ))
        return !0;
      l = l.next;
    }
    return !1;
  }
  function oa(l) {
    ia = l, fu = null, l = l.dependencies, l !== null && (l.firstContext = null);
  }
  function _t(l) {
    return rs(ia, l);
  }
  function qf(l, t) {
    return ia === null && oa(l), rs(l, t);
  }
  function rs(l, t) {
    var e = t._currentValue;
    if (t = { context: t, memoizedValue: e, next: null }, fu === null) {
      if (l === null) throw Error(s(308));
      fu = t, l.dependencies = { lanes: 0, firstContext: t }, l.flags |= 524288;
    } else fu = fu.next = t;
    return e;
  }
  var pd = typeof AbortController < "u" ? AbortController : function() {
    var l = [], t = this.signal = {
      aborted: !1,
      addEventListener: function(e, u) {
        l.push(u);
      }
    };
    this.abort = function() {
      t.aborted = !0, l.forEach(function(e) {
        return e();
      });
    };
  }, Bd = i.unstable_scheduleCallback, xd = i.unstable_NormalPriority, ot = {
    $$typeof: Kl,
    Consumer: null,
    Provider: null,
    _currentValue: null,
    _currentValue2: null,
    _threadCount: 0
  };
  function Sc() {
    return {
      controller: new pd(),
      data: /* @__PURE__ */ new Map(),
      refCount: 0
    };
  }
  function Hn(l) {
    l.refCount--, l.refCount === 0 && Bd(xd, function() {
      l.controller.abort();
    });
  }
  function vs(l, t) {
    if ((l.pendingLanes & 4194048) !== 0) {
      var e = l.transitionTypes;
      for (e === null && (e = l.transitionTypes = []), l = 0; l < t.length; l++) {
        var u = t[l];
        e.indexOf(u) === -1 && e.push(u);
      }
    }
  }
  var pn = null;
  function Yd(l) {
    var t = l.transitionTypes;
    return l.transitionTypes = null, t;
  }
  var Bn = null, Ec = 0, sa = 0, La = null;
  function qd(l, t) {
    if (Bn === null) {
      var e = Bn = [];
      Ec = 0, sa = x0(), La = {
        status: "pending",
        value: void 0,
        then: function(u) {
          e.push(u);
        }
      };
    }
    return Ec++, t.then(ds, ds), t;
  }
  function ds() {
    if (--Ec === 0 && (pn = null, Bn !== null)) {
      La !== null && (La.status = "fulfilled");
      var l = Bn;
      Bn = null, sa = 0, La = null;
      for (var t = 0; t < l.length; t++) (0, l[t])();
    }
  }
  function Gd(l, t) {
    var e = [], u = {
      status: "pending",
      value: null,
      reason: null,
      then: function(a) {
        e.push(a);
      }
    };
    return l.then(
      function() {
        u.status = "fulfilled", u.value = t;
        for (var a = 0; a < e.length; a++) (0, e[a])(t);
      },
      function(a) {
        for (u.status = "rejected", u.reason = a, a = 0; a < e.length; a++)
          (0, e[a])(void 0);
      }
    ), u;
  }
  var ms = p.S;
  p.S = function(l, t) {
    if (fv = Ct(), typeof t == "object" && t !== null && typeof t.then == "function" && qd(l, t), pn !== null)
      for (var e = nn; e !== null; )
        vs(e, pn), e = e.next;
    if (e = l.types, e !== null) {
      for (var u = nn; u !== null; )
        vs(u, e), u = u.next;
      if (sa !== 0) {
        u = pn, u === null && (u = pn = []);
        for (var a = 0; a < e.length; a++) {
          var n = e[a];
          u.indexOf(n) === -1 && u.push(n);
        }
      }
    }
    ms !== null && ms(l, t);
  };
  var ra = xt(null);
  function Tc() {
    var l = ra.current;
    return l !== null ? l : Ul.pooledCache;
  }
  function Gf(l, t) {
    t === null ? ll(ra, ra.current) : ll(ra, t.pool);
  }
  function ys() {
    var l = Tc();
    return l === null ? null : { parent: ot._currentValue, pool: l };
  }
  var Qa = Error(s(460)), Ac = Error(s(474)), Xf = Error(s(542)), jf = { then: function() {
  } };
  function gs(l) {
    return l = l.status, l === "fulfilled" || l === "rejected";
  }
  function hs(l, t, e) {
    switch (e = l[e], e === void 0 ? l.push(t) : e !== t && (t.then(Ye, Ye), t = e), t.status) {
      case "fulfilled":
        return t.value;
      case "rejected":
        throw l = t.reason, Es(l), l === void 0 && !("reason" in t) ? Error(s(600)) : l;
      default:
        if (typeof t.status == "string") t.then(Ye, Ye);
        else {
          if (l = Ul, l !== null && 100 < l.shellSuspendCounter)
            throw Error(s(482));
          l = t, l.status = "pending", l.then(
            function(u) {
              if (t.status === "pending") {
                var a = t;
                a.status = "fulfilled", a.value = u;
              }
            },
            function(u) {
              if (t.status === "pending") {
                var a = t;
                a.status = "rejected", a.reason = u;
              }
            }
          );
        }
        switch (t.status) {
          case "fulfilled":
            return t.value;
          case "rejected":
            throw l = t.reason, Es(l), l;
        }
        throw da = t, Qa;
    }
  }
  function va(l) {
    try {
      var t = l._init;
      return t(l._payload);
    } catch (e) {
      throw e !== null && typeof e == "object" && typeof e.then == "function" ? (da = e, Qa) : e;
    }
  }
  var da = null;
  function Ss() {
    if (da === null) throw Error(s(459));
    var l = da;
    return da = null, l;
  }
  function Es(l) {
    if (l === Qa || l === Xf)
      throw Error(s(483));
  }
  var Va = null, xn = 0;
  function Lf(l) {
    var t = xn;
    return xn += 1, Va === null && (Va = []), hs(Va, l, t);
  }
  function Du(l, t) {
    t = t.props.ref, l.ref = t !== void 0 ? t : null;
  }
  function Qf(l, t) {
    throw t.$$typeof === Q ? Error(s(525)) : (l = Object.prototype.toString.call(t), Error(
      s(
        31,
        l === "[object Object]" ? "object with keys {" + Object.keys(t).join(", ") + "}" : l
      )
    ));
  }
  function Ts(l) {
    function t(h, m) {
      if (l) {
        var E = h.deletions;
        E === null ? (h.deletions = [m], h.flags |= 16) : E.push(m);
      }
    }
    function e(h, m) {
      if (!l) return null;
      for (; m !== null; )
        t(h, m), m = m.sibling;
      return null;
    }
    function u(h) {
      for (var m = /* @__PURE__ */ new Map(); h !== null; )
        h.key === null ? m.set(h.index, h) : m.set(h.key, h), h = h.sibling;
      return m;
    }
    function a(h, m) {
      return h = au(h, m), h.index = 0, h.sibling = null, h;
    }
    function n(h, m, E) {
      return h.index = E, l ? (E = h.alternate, E !== null ? (E = E.index, E < m ? (h.flags |= 2, m) : E) : (h.flags |= 134217730, m)) : (h.flags |= 1048576, m);
    }
    function f(h) {
      return l && h.alternate === null && (h.flags |= 134217730), h;
    }
    function c(h, m, E, _) {
      return m === null || m.tag !== 6 ? (m = rc(E, h.mode, _), m.return = h, m) : (m = a(m, E), m.return = h, m);
    }
    function v(h, m, E, _) {
      var B = E.type;
      return B === mt ? (h = A(
        h,
        m,
        E.props.children,
        _,
        E.key
      ), Du(h, E), h) : m !== null && (m.elementType === B || typeof B == "object" && B !== null && B.$$typeof === Sl && va(B) === m.type) ? (m = a(m, E.props), Du(m, E), m.return = h, m) : (m = Uf(
        E.type,
        E.key,
        E.props,
        null,
        h.mode,
        _
      ), Du(m, E), m.return = h, m);
    }
    function S(h, m, E, _) {
      return m === null || m.tag !== 4 || m.stateNode.containerInfo !== E.containerInfo || m.stateNode.implementation !== E.implementation ? (m = vc(E, h.mode, _), m.return = h, m) : (m = a(m, E.children || []), m.return = h, m);
    }
    function A(h, m, E, _, B) {
      return m === null || m.tag !== 7 ? (m = na(
        E,
        h.mode,
        _,
        B
      ), m.return = h, m) : (m = a(m, E), m.return = h, m);
    }
    function z(h, m, E) {
      if (typeof m == "string" && m !== "" || typeof m == "number" || typeof m == "bigint")
        return m = rc(
          "" + m,
          h.mode,
          E
        ), m.return = h, m;
      if (typeof m == "object" && m !== null) {
        switch (m.$$typeof) {
          case Pl:
            return E = Uf(
              m.type,
              m.key,
              m.props,
              null,
              h.mode,
              E
            ), Du(E, m), E.return = h, E;
          case Zl:
            return m = vc(
              m,
              h.mode,
              E
            ), m.return = h, m;
          case Sl:
            return m = va(m), z(h, m, E);
        }
        if (gl(m) || G(m))
          return m = na(
            m,
            h.mode,
            E,
            null
          ), m.return = h, m;
        if (typeof m.then == "function")
          return z(h, Lf(m), E);
        if (m.$$typeof === Kl)
          return z(
            h,
            qf(h, m),
            E
          );
        Qf(h, m);
      }
      return null;
    }
    function g(h, m, E, _) {
      var B = m !== null ? m.key : null;
      if (typeof E == "string" && E !== "" || typeof E == "number" || typeof E == "bigint")
        return B !== null ? null : c(h, m, "" + E, _);
      if (typeof E == "object" && E !== null) {
        switch (E.$$typeof) {
          case Pl:
            return E.key === B ? v(h, m, E, _) : null;
          case Zl:
            return E.key === B ? S(h, m, E, _) : null;
          case Sl:
            return E = va(E), g(h, m, E, _);
        }
        if (gl(E) || G(E))
          return B !== null ? null : A(h, m, E, _, null);
        if (typeof E.then == "function")
          return g(
            h,
            m,
            Lf(E),
            _
          );
        if (E.$$typeof === Kl)
          return g(
            h,
            m,
            qf(h, E),
            _
          );
        Qf(h, E);
      }
      return null;
    }
    function T(h, m, E, _, B) {
      if (typeof _ == "string" && _ !== "" || typeof _ == "number" || typeof _ == "bigint")
        return h = h.get(E) || null, c(m, h, "" + _, B);
      if (typeof _ == "object" && _ !== null) {
        switch (_.$$typeof) {
          case Pl:
            return h = h.get(
              _.key === null ? E : _.key
            ) || null, v(m, h, _, B);
          case Zl:
            return h = h.get(
              _.key === null ? E : _.key
            ) || null, S(m, h, _, B);
          case Sl:
            return _ = va(_), T(
              h,
              m,
              E,
              _,
              B
            );
        }
        if (gl(_) || G(_))
          return h = h.get(E) || null, A(m, h, _, B, null);
        if (typeof _.then == "function")
          return T(
            h,
            m,
            E,
            Lf(_),
            B
          );
        if (_.$$typeof === Kl)
          return T(
            h,
            m,
            E,
            qf(m, _),
            B
          );
        Qf(m, _);
      }
      return null;
    }
    function R(h, m, E, _) {
      for (var B = null, vl = null, j = m, F = m = 0, vt = null; j !== null && F < E.length; F++) {
        j.index > F ? (vt = j, j = null) : vt = j.sibling;
        var hl = g(
          h,
          j,
          E[F],
          _
        );
        if (hl === null) {
          j === null && (j = vt);
          break;
        }
        l && j && hl.alternate === null && t(h, j), m = n(hl, m, F), vl === null ? B = hl : vl.sibling = hl, vl = hl, j = vt;
      }
      if (F === E.length)
        return e(h, j), al && nu(h, F), B;
      if (j === null) {
        for (; F < E.length; F++)
          j = z(h, E[F], _), j !== null && (m = n(
            j,
            m,
            F
          ), vl === null ? B = j : vl.sibling = j, vl = j);
        return al && nu(h, F), B;
      }
      for (j = u(j); F < E.length; F++)
        vt = T(
          j,
          h,
          F,
          E[F],
          _
        ), vt !== null && (l && (hl = vt.alternate, hl !== null && j.delete(hl.key === null ? F : hl.key)), m = n(
          vt,
          m,
          F
        ), vl === null ? B = vt : vl.sibling = vt, vl = vt);
      return l && j.forEach(function(Ju) {
        return t(h, Ju);
      }), al && nu(h, F), B;
    }
    function Y(h, m, E, _) {
      if (E == null) throw Error(s(151));
      for (var B = null, vl = null, j = m, F = m = 0, vt = null, hl = E.next(); j !== null && !hl.done; F++, hl = E.next()) {
        j.index > F ? (vt = j, j = null) : vt = j.sibling;
        var Ju = g(h, j, hl.value, _);
        if (Ju === null) {
          j === null && (j = vt);
          break;
        }
        l && j && Ju.alternate === null && t(h, j), m = n(Ju, m, F), vl === null ? B = Ju : vl.sibling = Ju, vl = Ju, j = vt;
      }
      if (hl.done)
        return e(h, j), al && nu(h, F), B;
      if (j === null) {
        for (; !hl.done; F++, hl = E.next())
          hl = z(h, hl.value, _), hl !== null && (m = n(hl, m, F), vl === null ? B = hl : vl.sibling = hl, vl = hl);
        return al && nu(h, F), B;
      }
      for (j = u(j); !hl.done; F++, hl = E.next())
        hl = T(j, h, F, hl.value, _), hl !== null && (l && (vt = hl.alternate, vt !== null && j.delete(
          vt.key === null ? F : vt.key
        )), m = n(hl, m, F), vl === null ? B = hl : vl.sibling = hl, vl = hl);
      return l && j.forEach(function(Sy) {
        return t(h, Sy);
      }), al && nu(h, F), B;
    }
    function el(h, m, E, _) {
      if (typeof E == "object" && E !== null && E.type === mt && E.key === null && E.props.ref === void 0 && (E = E.props.children), typeof E == "object" && E !== null) {
        switch (E.$$typeof) {
          case Pl:
            l: {
              for (var B = E.key; m !== null; ) {
                if (m.key === B) {
                  if (B = E.type, B === mt) {
                    if (m.tag === 7) {
                      e(
                        h,
                        m.sibling
                      ), _ = a(
                        m,
                        E.props.children
                      ), Du(_, E), _.return = h, h = _;
                      break l;
                    }
                  } else if (m.elementType === B || typeof B == "object" && B !== null && B.$$typeof === Sl && va(B) === m.type) {
                    e(
                      h,
                      m.sibling
                    ), _ = a(m, E.props), Du(_, E), _.return = h, h = _;
                    break l;
                  }
                  e(h, m);
                  break;
                } else t(h, m);
                m = m.sibling;
              }
              E.type === mt ? (_ = na(
                E.props.children,
                h.mode,
                _,
                E.key
              ), Du(_, E), _.return = h, h = _) : (_ = Uf(
                E.type,
                E.key,
                E.props,
                null,
                h.mode,
                _
              ), Du(_, E), _.return = h, h = _);
            }
            return f(h);
          case Zl:
            l: {
              for (B = E.key; m !== null; ) {
                if (m.key === B)
                  if (m.tag === 4 && m.stateNode.containerInfo === E.containerInfo && m.stateNode.implementation === E.implementation) {
                    e(
                      h,
                      m.sibling
                    ), _ = a(m, E.children || []), _.return = h, h = _;
                    break l;
                  } else {
                    e(h, m);
                    break;
                  }
                else t(h, m);
                m = m.sibling;
              }
              _ = vc(E, h.mode, _), _.return = h, h = _;
            }
            return f(h);
          case Sl:
            return E = va(E), el(
              h,
              m,
              E,
              _
            );
        }
        if (gl(E))
          return R(
            h,
            m,
            E,
            _
          );
        if (G(E)) {
          if (B = G(E), typeof B != "function") throw Error(s(150));
          return E = B.call(E), Y(
            h,
            m,
            E,
            _
          );
        }
        if (typeof E.then == "function")
          return el(
            h,
            m,
            Lf(E),
            _
          );
        if (E.$$typeof === Kl)
          return el(
            h,
            m,
            qf(h, E),
            _
          );
        Qf(h, E);
      }
      return typeof E == "string" && E !== "" || typeof E == "number" || typeof E == "bigint" ? (E = "" + E, m !== null && m.tag === 6 ? (e(h, m.sibling), _ = a(m, E), _.return = h, h = _) : (e(h, m), _ = rc(E, h.mode, _), _.return = h, h = _), f(h)) : e(h, m);
    }
    return function(h, m, E, _) {
      try {
        xn = 0;
        var B = el(
          h,
          m,
          E,
          _
        );
        return Va = null, B;
      } catch (j) {
        if (j === Qa || j === Xf) throw j;
        var vl = Zt(29, j, null, h.mode);
        return vl.lanes = _, vl.return = h, vl;
      } finally {
      }
    };
  }
  var ma = Ts(!0), As = Ts(!1), Ru = !1;
  function bc(l) {
    l.updateQueue = {
      baseState: l.memoizedState,
      firstBaseUpdate: null,
      lastBaseUpdate: null,
      shared: { pending: null, lanes: 0, hiddenCallbacks: null },
      callbacks: null
    };
  }
  function _c(l, t) {
    l = l.updateQueue, t.updateQueue === l && (t.updateQueue = {
      baseState: l.baseState,
      firstBaseUpdate: l.firstBaseUpdate,
      lastBaseUpdate: l.lastBaseUpdate,
      shared: l.shared,
      callbacks: null
    });
  }
  function Nu(l) {
    return { lane: l, tag: 0, payload: null, callback: null, next: null };
  }
  function Cu(l, t, e) {
    var u = l.updateQueue;
    if (u === null) return null;
    if (u = u.shared, (Tl & 2) !== 0) {
      var a = u.pending;
      return a === null ? t.next = t : (t.next = a.next, a.next = t), u.pending = t, t = Cf(l), as(l, null, e), t;
    }
    return Nf(l, u, t, e), Cf(l);
  }
  function Yn(l, t, e) {
    if (t = t.updateQueue, t !== null && (t = t.shared, (e & 4194048) !== 0)) {
      var u = t.lanes;
      u &= l.pendingLanes, e |= u, t.lanes = e, Qt(l, e);
    }
  }
  function zc(l, t) {
    var e = l.updateQueue, u = l.alternate;
    if (u !== null && (u = u.updateQueue, e === u)) {
      var a = null, n = null;
      if (e = e.firstBaseUpdate, e !== null) {
        do {
          var f = {
            lane: e.lane,
            tag: e.tag,
            payload: e.payload,
            callback: null,
            next: null
          };
          n === null ? a = n = f : n = n.next = f, e = e.next;
        } while (e !== null);
        n === null ? a = n = t : n = n.next = t;
      } else a = n = t;
      e = {
        baseState: u.baseState,
        firstBaseUpdate: a,
        lastBaseUpdate: n,
        shared: u.shared,
        callbacks: u.callbacks
      }, l.updateQueue = e;
      return;
    }
    l = e.lastBaseUpdate, l === null ? e.firstBaseUpdate = t : l.next = t, e.lastBaseUpdate = t;
  }
  var Oc = !1;
  function qn() {
    if (Oc) {
      var l = La;
      if (l !== null) throw l;
    }
  }
  function Gn(l, t, e, u) {
    Oc = !1;
    var a = l.updateQueue;
    Ru = !1;
    var n = a.firstBaseUpdate, f = a.lastBaseUpdate, c = a.shared.pending;
    if (c !== null) {
      a.shared.pending = null;
      var v = c, S = v.next;
      v.next = null, f === null ? n = S : f.next = S, f = v;
      var A = l.alternate;
      A !== null && (A = A.updateQueue, c = A.lastBaseUpdate, c !== f && (c === null ? A.firstBaseUpdate = S : c.next = S, A.lastBaseUpdate = v));
    }
    if (n !== null) {
      var z = a.baseState;
      f = 0, A = S = v = null, c = n;
      do {
        var g = c.lane & -536870913, T = g !== c.lane;
        if (T ? (rl & g) === g : (u & g) === g) {
          g !== 0 && g === sa && (Oc = !0), A !== null && (A = A.next = {
            lane: 0,
            tag: c.tag,
            payload: c.payload,
            callback: null,
            next: null
          });
          l: {
            var R = l, Y = c;
            g = t;
            var el = e;
            switch (Y.tag) {
              case 1:
                if (R = Y.payload, typeof R == "function") {
                  z = R.call(el, z, g);
                  break l;
                }
                z = R;
                break l;
              case 3:
                R.flags = R.flags & -65537 | 128;
              case 0:
                if (R = Y.payload, g = typeof R == "function" ? R.call(el, z, g) : R, g == null) break l;
                z = P({}, z, g);
                break l;
              case 2:
                Ru = !0;
            }
          }
          g = c.callback, g !== null && (l.flags |= 64, T && (l.flags |= 8192), T = a.callbacks, T === null ? a.callbacks = [g] : T.push(g));
        } else
          T = {
            lane: g,
            tag: c.tag,
            payload: c.payload,
            callback: c.callback,
            next: null
          }, A === null ? (S = A = T, v = z) : A = A.next = T, f |= g;
        if (c = c.next, c === null) {
          if (c = a.shared.pending, c === null)
            break;
          T = c, c = T.next, T.next = null, a.lastBaseUpdate = T, a.shared.pending = null;
        }
      } while (!0);
      A === null && (v = z), a.baseState = v, a.firstBaseUpdate = S, a.lastBaseUpdate = A, n === null && (a.shared.lanes = 0), qu |= f, l.lanes = f, l.memoizedState = z;
    }
  }
  function bs(l, t) {
    if (typeof l != "function")
      throw Error(s(191, l));
    l.call(t);
  }
  function _s(l, t) {
    var e = l.callbacks;
    if (e !== null)
      for (l.callbacks = null, l = 0; l < e.length; l++)
        bs(e[l], t);
  }
  var Uu = xt(null), Vf = xt(0);
  function zs(l, t) {
    l = vu, ll(Vf, l), ll(Uu, t), vu = l | t.baseLanes;
  }
  function Mc() {
    ll(Vf, vu), ll(Uu, Uu.current);
  }
  function Dc() {
    vu = Vf.current, Ol(Uu), Ol(Vf);
  }
  var zt = xt(null), Ht = null;
  function Hu(l) {
    var t = l.alternate;
    ll(Ot, Ot.current & 1), ll(zt, l), Ht === null && (t === null || Uu.current !== null || t.memoizedState !== null) && (Ht = l);
  }
  function Rc(l) {
    ll(Ot, Ot.current), ll(zt, l), Ht === null && (Ht = l);
  }
  function Os(l) {
    l.tag === 22 ? (ll(Ot, Ot.current), ll(zt, l), Ht === null && (Ht = l)) : pu();
  }
  function pu() {
    ll(Ot, Ot.current), ll(zt, zt.current);
  }
  function te(l) {
    Ol(zt), Ht === l && (Ht = null), Ol(Ot);
  }
  var Ot = xt(0);
  function Xn(l, t) {
    ll(zt, zt.current), ll(Ot, t);
  }
  function Nc(l) {
    Ol(Ot), Ol(zt), Ht === l && (Ht = null);
  }
  function Zf(l) {
    for (var t = l; t !== null; ) {
      if (t.tag === 13) {
        var e = t.memoizedState;
        if (e !== null && (e = e.dehydrated, e === null || I0(e) || k0(e)))
          return t;
      } else if (t.tag === 19 && t.memoizedProps.revealOrder !== "independent") {
        if ((t.flags & 128) !== 0) return t;
      } else if (t.child !== null) {
        t.child.return = t, t = t.child;
        continue;
      }
      if (t === l) break;
      for (; t.sibling === null; ) {
        if (t.return === null || t.return === l) return null;
        t = t.return;
      }
      t.sibling.return = t.return, t = t.sibling;
    }
    return null;
  }
  var cu = 0, tl = null, Dl = null, st = null, Kf = !1, Za = !1, ya = !1, Jf = 0, jn = 0, Ka = null, Xd = 0;
  function $l() {
    throw Error(s(321));
  }
  function Cc(l, t) {
    if (t === null) return !1;
    for (var e = 0; e < t.length && e < l.length; e++)
      if (!le(l[e], t[e])) return !1;
    return !0;
  }
  function Uc(l, t, e, u, a, n) {
    return cu = n, tl = t, t.memoizedState = null, t.updateQueue = null, t.lanes = 0, p.H = l === null || l.memoizedState === null ? cr : or, ya = !1, n = e(u, a), ya = !1, Za && (n = Ds(
      t,
      e,
      u,
      a
    )), Ms(l), n;
  }
  function Ms(l) {
    p.H = Pf;
    var t = Dl !== null && Dl.next !== null;
    if (cu = 0, st = Dl = tl = null, Kf = !1, jn = 0, Ka = null, t) throw Error(s(300));
    l === null || rt || (l = l.dependencies, l !== null && Yf(l) && (rt = !0));
  }
  function Ds(l, t, e, u) {
    tl = l;
    var a = 0;
    do {
      if (Za && (Ka = null), jn = 0, Za = !1, 25 <= a) throw Error(s(301));
      if (a += 1, st = Dl = null, l.updateQueue != null) {
        var n = l.updateQueue;
        n.lastEffect = null, n.events = null, n.stores = null, n.memoCache != null && (n.memoCache.index = 0);
      }
      p.H = Fd, n = t(e, u);
    } while (Za);
    return n;
  }
  function jd() {
    var l = p.H, t = l.useState()[0];
    return t = typeof t.then == "function" ? Ln(t) : t, l = l.useState()[0], (Dl !== null ? Dl.memoizedState : null) !== l && (tl.flags |= 1024), t;
  }
  function Hc() {
    var l = Jf !== 0;
    return Jf = 0, l;
  }
  function pc(l, t, e) {
    t.updateQueue = l.updateQueue, t.flags &= -2053, l.lanes &= ~e;
  }
  function Bc(l) {
    if (Kf) {
      for (l = l.memoizedState; l !== null; ) {
        var t = l.queue;
        t !== null && (t.pending = null), l = l.next;
      }
      Kf = !1;
    }
    cu = 0, st = Dl = tl = null, Za = !1, jn = Jf = 0, Ka = null;
  }
  function qt() {
    var l = {
      memoizedState: null,
      baseState: null,
      baseQueue: null,
      queue: null,
      next: null
    };
    return st === null ? tl.memoizedState = st = l : st = st.next = l, st;
  }
  function ut() {
    if (Dl === null) {
      var l = tl.alternate;
      l = l !== null ? l.memoizedState : null;
    } else l = Dl.next;
    var t = st === null ? tl.memoizedState : st.next;
    if (t !== null)
      st = t, Dl = l;
    else {
      if (l === null)
        throw tl.alternate === null ? Error(s(467)) : Error(s(310));
      Dl = l, l = {
        memoizedState: Dl.memoizedState,
        baseState: Dl.baseState,
        baseQueue: Dl.baseQueue,
        queue: Dl.queue,
        next: null
      }, st === null ? tl.memoizedState = st = l : st = st.next = l;
    }
    return st;
  }
  function Ff() {
    return { lastEffect: null, events: null, stores: null, memoCache: null };
  }
  function Ln(l) {
    var t = jn;
    return jn += 1, Ka === null && (Ka = []), l = hs(Ka, l, t), t = tl, (st === null ? t.memoizedState : st.next) === null && (t = t.alternate, p.H = t === null || t.memoizedState === null ? cr : or), l;
  }
  function wf(l) {
    if (l !== null && typeof l == "object") {
      if (typeof l.then == "function") return Ln(l);
      if (l.$$typeof === D) return;
      if (l.$$typeof === Kl) return _t(l);
    }
    throw Error(s(438, String(l)));
  }
  function xc(l) {
    var t = null, e = tl.updateQueue;
    if (e !== null && (t = e.memoCache), t == null) {
      var u = tl.alternate;
      u !== null && (u = u.updateQueue, u !== null && (u = u.memoCache, u != null && (t = {
        data: u.data.map(function(a) {
          return a.slice();
        }),
        index: 0
      })));
    }
    if (t == null && (t = { data: [], index: 0 }), e === null && (e = Ff(), tl.updateQueue = e), e.memoCache = t, e = t.data[t.index], e === void 0)
      for (e = t.data[t.index] = Array(l), u = 0; u < l; u++)
        e[u] = we;
    return t.index++, e;
  }
  function ou(l, t) {
    return typeof t == "function" ? t(l) : t;
  }
  function Wf(l) {
    var t = ut();
    return Yc(t, Dl, l);
  }
  function Yc(l, t, e) {
    var u = l.queue;
    if (u === null) throw Error(s(311));
    u.lastRenderedReducer = e;
    var a = l.baseQueue, n = u.pending;
    if (n !== null) {
      if (a !== null) {
        var f = a.next;
        a.next = n.next, n.next = f;
      }
      t.baseQueue = a = n, u.pending = null;
    }
    if (n = l.baseState, a === null) l.memoizedState = n;
    else {
      t = a.next;
      var c = f = null, v = null, S = t, A = !1;
      do {
        var z = S.lane & -536870913;
        if (z !== S.lane ? (rl & z) === z : (cu & z) === z) {
          var g = S.revertLane;
          if (g === 0)
            v !== null && (v = v.next = {
              lane: 0,
              revertLane: 0,
              gesture: null,
              action: S.action,
              hasEagerState: S.hasEagerState,
              eagerState: S.eagerState,
              next: null
            }), z === sa && (A = !0);
          else if ((cu & g) === g) {
            S = S.next, g === sa && (A = !0);
            continue;
          } else
            z = {
              lane: 0,
              revertLane: S.revertLane,
              gesture: null,
              action: S.action,
              hasEagerState: S.hasEagerState,
              eagerState: S.eagerState,
              next: null
            }, v === null ? (c = v = z, f = n) : v = v.next = z, tl.lanes |= g, qu |= g;
          z = S.action, ya && e(n, z), n = S.hasEagerState ? S.eagerState : e(n, z);
        } else
          g = {
            lane: z,
            revertLane: S.revertLane,
            gesture: S.gesture,
            action: S.action,
            hasEagerState: S.hasEagerState,
            eagerState: S.eagerState,
            next: null
          }, v === null ? (c = v = g, f = n) : v = v.next = g, tl.lanes |= z, qu |= z;
        S = S.next;
      } while (S !== null && S !== t);
      if (v === null ? f = n : v.next = c, !le(n, l.memoizedState) && (rt = !0, A && (e = La, e !== null)))
        throw e;
      l.memoizedState = n, l.baseState = f, l.baseQueue = v, u.lastRenderedState = n;
    }
    return a === null && (u.lanes = 0), [l.memoizedState, u.dispatch];
  }
  function qc(l) {
    var t = ut(), e = t.queue;
    if (e === null) throw Error(s(311));
    e.lastRenderedReducer = l;
    var u = e.dispatch, a = e.pending, n = t.memoizedState;
    if (a !== null) {
      e.pending = null;
      var f = a = a.next;
      do
        n = l(n, f.action), f = f.next;
      while (f !== a);
      le(n, t.memoizedState) || (rt = !0), t.memoizedState = n, t.baseQueue === null && (t.baseState = n), e.lastRenderedState = n;
    }
    return [n, u];
  }
  function Rs(l, t, e) {
    var u = tl, a = ut(), n = al;
    if (n) {
      if (e === void 0) throw Error(s(407));
      e = e();
    } else e = t();
    var f = !le(
      (Dl || a).memoizedState,
      e
    );
    if (f && (a.memoizedState = e, rt = !0), a = a.queue, jc(Us.bind(null, u, a, l), [
      l
    ]), l = a.getSnapshot !== t || f || st !== null && (st.memoizedState.tag & 1) !== 0, Ja(
      l ? 9 : 8,
      { destroy: void 0 },
      Cs.bind(null, u, a, e, t),
      null
    ), l) {
      if (u.flags |= 2048, Ul === null) throw Error(s(349));
      n || (cu & 127) !== 0 || Ns(u, t, e);
    }
    return e;
  }
  function Ns(l, t, e) {
    l.flags |= 16384, l = { getSnapshot: t, value: e }, t = tl.updateQueue, t === null ? (t = Ff(), tl.updateQueue = t, t.stores = [l]) : (e = t.stores, e === null ? t.stores = [l] : e.push(l));
  }
  function Cs(l, t, e, u) {
    t.value = e, t.getSnapshot = u, Hs(t) && ps(l);
  }
  function Us(l, t, e) {
    return e(function() {
      Hs(t) && ps(l);
    });
  }
  function Hs(l) {
    var t = l.getSnapshot;
    l = l.value;
    try {
      var e = t();
      return !le(l, e);
    } catch {
      return !0;
    }
  }
  function ps(l) {
    var t = aa(l, 2);
    t !== null && wt(t, l, 2);
  }
  function Gc(l) {
    var t = qt();
    if (typeof l == "function") {
      var e = l;
      if (l = e(), ya) {
        C(!0);
        try {
          e();
        } finally {
          C(!1);
        }
      }
    }
    return t.memoizedState = t.baseState = l, t.queue = {
      pending: null,
      lanes: 0,
      dispatch: null,
      lastRenderedReducer: ou,
      lastRenderedState: l
    }, t;
  }
  function Bs(l, t, e, u) {
    return l.baseState = e, Yc(
      l,
      Dl,
      typeof u == "function" ? u : ou
    );
  }
  function Ld(l, t, e, u, a) {
    if (kf(l)) throw Error(s(485));
    if (l = t.action, l !== null) {
      var n = {
        payload: a,
        action: l,
        next: null,
        isTransition: !0,
        status: "pending",
        value: null,
        reason: null,
        listeners: [],
        then: function(f) {
          n.listeners.push(f);
        }
      };
      p.T !== null ? e(!0) : n.isTransition = !1, u(n), e = t.pending, e === null ? (n.next = t.pending = n, xs(t, n)) : (n.next = e.next, t.pending = e.next = n);
    }
  }
  function xs(l, t) {
    var e = t.action, u = t.payload, a = l.state;
    if (t.isTransition) {
      var n = p.T, f = {};
      f.types = n !== null ? n.types : null, p.T = f;
      try {
        var c = e(a, u), v = p.S;
        v !== null && v(f, c), Ys(l, t, c);
      } catch (S) {
        Xc(l, t, S);
      } finally {
        n !== null && f.types !== null && (n.types = f.types), p.T = n;
      }
    } else
      try {
        n = e(a, u), Ys(l, t, n);
      } catch (S) {
        Xc(l, t, S);
      }
  }
  function Ys(l, t, e) {
    e !== null && typeof e == "object" && typeof e.then == "function" ? e.then(
      function(u) {
        qs(l, t, u);
      },
      function(u) {
        return Xc(l, t, u);
      }
    ) : qs(l, t, e);
  }
  function qs(l, t, e) {
    t.status = "fulfilled", t.value = e, Gs(t), l.state = e, t = l.pending, t !== null && (e = t.next, e === t ? l.pending = null : (e = e.next, t.next = e, xs(l, e)));
  }
  function Xc(l, t, e) {
    var u = l.pending;
    if (l.pending = null, u !== null) {
      u = u.next;
      do
        t.status = "rejected", t.reason = e, Gs(t), t = t.next;
      while (t !== u);
    }
    l.action = null;
  }
  function Gs(l) {
    l = l.listeners;
    for (var t = 0; t < l.length; t++) (0, l[t])();
  }
  function Xs(l, t) {
    return t;
  }
  function js(l, t) {
    if (al) {
      var e = Ul.formState;
      if (e !== null) {
        l: {
          var u = tl;
          if (al) {
            if (Bl) {
              t: {
                for (var a = Bl, n = ye; a.nodeType !== 8; ) {
                  if (!n) {
                    a = null;
                    break t;
                  }
                  if (a = he(
                    a.nextSibling
                  ), a === null) {
                    a = null;
                    break t;
                  }
                }
                n = a.data, a = n === "F!" || n === "F" ? a : null;
              }
              if (a) {
                Bl = he(
                  a.nextSibling
                ), u = a.data === "F!";
                break l;
              }
            }
            Ou(u);
          }
          u = !1;
        }
        u && (t = e[0]);
      }
    }
    return e = qt(), e.memoizedState = e.baseState = t, u = {
      pending: null,
      lanes: 0,
      dispatch: null,
      lastRenderedReducer: Xs,
      lastRenderedState: t
    }, e.queue = u, e = nr.bind(
      null,
      tl,
      u
    ), u.dispatch = e, u = Gc(!1), n = Kc.bind(
      null,
      tl,
      !1,
      u.queue
    ), u = qt(), a = {
      state: t,
      dispatch: null,
      action: l,
      pending: null
    }, u.queue = a, e = Ld.bind(
      null,
      tl,
      a,
      n,
      e
    ), a.dispatch = e, u.memoizedState = l, [t, e, !1];
  }
  function Ls(l) {
    var t = ut();
    return Qs(t, Dl, l);
  }
  function Qs(l, t, e) {
    if (t = Yc(
      l,
      t,
      Xs
    )[0], l = Wf(ou)[0], typeof t == "object" && t !== null && typeof t.then == "function")
      try {
        var u = Ln(t);
      } catch (f) {
        throw f === Qa ? Xf : f;
      }
    else u = t;
    t = ut();
    var a = t.queue, n = a.dispatch;
    return e !== t.memoizedState && (tl.flags |= 2048, Ja(
      9,
      { destroy: void 0 },
      Qd.bind(null, a, e),
      null
    )), [u, n, l];
  }
  function Qd(l, t) {
    l.action = t;
  }
  function Vs(l) {
    var t = ut(), e = Dl;
    if (e !== null)
      return Qs(t, e, l);
    ut(), t = t.memoizedState, e = ut();
    var u = e.queue.dispatch;
    return e.memoizedState = l, [t, u, !1];
  }
  function Ja(l, t, e, u) {
    return l = { tag: l, create: e, deps: u, inst: t, next: null }, t = tl.updateQueue, t === null && (t = Ff(), tl.updateQueue = t), e = t.lastEffect, e === null ? t.lastEffect = l.next = l : (u = e.next, e.next = l, l.next = u, t.lastEffect = l), l;
  }
  function Zs() {
    return ut().memoizedState;
  }
  function $f(l, t, e, u) {
    var a = qt();
    tl.flags |= l, a.memoizedState = Ja(
      1 | t,
      { destroy: void 0 },
      e,
      u === void 0 ? null : u
    );
  }
  function If(l, t, e, u) {
    var a = ut();
    u = u === void 0 ? null : u;
    var n = a.memoizedState.inst;
    Dl !== null && u !== null && Cc(u, Dl.memoizedState.deps) ? a.memoizedState = Ja(t, n, e, u) : (tl.flags |= l, a.memoizedState = Ja(
      1 | t,
      n,
      e,
      u
    ));
  }
  function Ks(l, t) {
    $f(8390656, 8, l, t);
  }
  function jc(l, t) {
    If(2048, 8, l, t);
  }
  function Vd(l) {
    tl.flags |= 4;
    var t = tl.updateQueue;
    if (t === null)
      t = Ff(), tl.updateQueue = t, t.events = [l];
    else {
      var e = t.events;
      e === null ? t.events = [l] : e.push(l);
    }
  }
  function Js(l) {
    var t = ut().memoizedState;
    return Vd({ ref: t, nextImpl: l }), function() {
      if ((Tl & 2) !== 0) throw Error(s(440));
      return t.impl.apply(void 0, arguments);
    };
  }
  function Fs(l, t) {
    return If(4, 2, l, t);
  }
  function ws(l, t) {
    return If(4, 4, l, t);
  }
  function Ws(l, t) {
    if (typeof t == "function") {
      l = l();
      var e = t(l);
      return function() {
        typeof e == "function" ? e() : t(null);
      };
    }
    if (t != null)
      return l = l(), t.current = l, function() {
        t.current = null;
      };
  }
  function $s(l, t, e) {
    e = e != null ? e.concat([l]) : null, If(4, 4, Ws.bind(null, t, l), e);
  }
  function Lc() {
  }
  function Is(l, t) {
    var e = ut();
    t = t === void 0 ? null : t;
    var u = e.memoizedState;
    return t !== null && Cc(t, u[1]) ? u[0] : (e.memoizedState = [l, t], l);
  }
  function ks(l, t) {
    var e = ut();
    t = t === void 0 ? null : t;
    var u = e.memoizedState;
    if (t !== null && Cc(t, u[1]))
      return u[0];
    if (u = l(), ya) {
      C(!0);
      try {
        l();
      } finally {
        C(!1);
      }
    }
    return e.memoizedState = [u, t], u;
  }
  function Qc(l, t, e) {
    return e === void 0 || (cu & 1073741824) !== 0 && (rl & 261930) === 0 ? l.memoizedState = t : (l.memoizedState = e, l = cv(), tl.lanes |= l, qu |= l, e);
  }
  function Ps(l, t, e, u) {
    return le(e, t) ? e : Uu.current !== null ? (l = Qc(l, e, u), le(l, t) || (rt = !0), l) : (cu & 106) === 0 || (cu & 1073741824) !== 0 && (rl & 261930) === 0 ? (rt = !0, l.memoizedState = e) : (l = cv(), tl.lanes |= l, qu |= l, t);
  }
  function lr(l, t, e, u, a) {
    var n = J.p;
    J.p = n !== 0 && 8 > n ? n : 8;
    var f = p.T, c = {};
    c.types = f !== null ? f.types : null, p.T = c, Kc(l, !1, t, e);
    try {
      var v = a(), S = p.S;
      if (S !== null && S(c, v), v !== null && typeof v == "object" && typeof v.then == "function") {
        var A = Gd(
          v,
          u
        );
        Qn(
          l,
          t,
          A,
          ne(l)
        );
      } else
        Qn(
          l,
          t,
          u,
          ne(l)
        );
    } catch (z) {
      Qn(
        l,
        t,
        { then: function() {
        }, status: "rejected", reason: z },
        ne()
      );
    } finally {
      J.p = n, f !== null && c.types !== null && (f.types = c.types), p.T = f;
    }
  }
  function Zd() {
  }
  function Vc(l, t, e, u) {
    if (l.tag !== 5) throw Error(s(476));
    var a = tr(l).queue;
    lr(
      l,
      a,
      t,
      It,
      e === null ? Zd : function() {
        return er(l), e(u);
      }
    );
  }
  function tr(l) {
    var t = l.memoizedState;
    if (t !== null) return t;
    t = {
      memoizedState: It,
      baseState: It,
      baseQueue: null,
      queue: {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: ou,
        lastRenderedState: It
      },
      next: null
    };
    var e = {};
    return t.next = {
      memoizedState: e,
      baseState: e,
      baseQueue: null,
      queue: {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: ou,
        lastRenderedState: e
      },
      next: null
    }, l.memoizedState = t, l = l.alternate, l !== null && (l.memoizedState = t), t;
  }
  function er(l) {
    var t = tr(l);
    t.next === null && (t = l.alternate.memoizedState), Qn(
      l,
      t.next.queue,
      {},
      ne()
    );
  }
  function Zc() {
    return _t(vn);
  }
  function ur() {
    return ut().memoizedState;
  }
  function ar() {
    return ut().memoizedState;
  }
  function Kd(l) {
    for (var t = l.return; t !== null; ) {
      switch (t.tag) {
        case 24:
        case 3:
          var e = ne();
          l = Nu(e);
          var u = Cu(t, l, e);
          u !== null && (wt(u, t, e), Yn(u, t, e)), t = { cache: Sc() }, l.payload = t;
          return;
      }
      t = t.return;
    }
  }
  function Jd(l, t, e) {
    var u = ne();
    e = {
      lane: u,
      revertLane: 0,
      gesture: null,
      action: e,
      hasEagerState: !1,
      eagerState: null,
      next: null
    }, kf(l) ? fr(t, e) : (e = oc(l, t, e, u), e !== null && (wt(e, l, u), ir(e, t, u)));
  }
  function nr(l, t, e) {
    var u = ne();
    Qn(l, t, e, u);
  }
  function Qn(l, t, e, u) {
    var a = {
      lane: u,
      revertLane: 0,
      gesture: null,
      action: e,
      hasEagerState: !1,
      eagerState: null,
      next: null
    };
    if (kf(l)) fr(t, a);
    else {
      var n = l.alternate;
      if (l.lanes === 0 && (n === null || n.lanes === 0) && (n = t.lastRenderedReducer, n !== null))
        try {
          var f = t.lastRenderedState, c = n(f, e);
          if (a.hasEagerState = !0, a.eagerState = c, le(c, f))
            return Nf(l, t, a, 0), Ul === null && Rf(), !1;
        } catch {
        } finally {
        }
      if (e = oc(l, t, a, u), e !== null)
        return wt(e, l, u), ir(e, t, u), !0;
    }
    return !1;
  }
  function Kc(l, t, e, u) {
    if (u = {
      lane: 2,
      revertLane: x0(),
      gesture: null,
      action: u,
      hasEagerState: !1,
      eagerState: null,
      next: null
    }, kf(l)) {
      if (t) throw Error(s(479));
    } else
      t = oc(
        l,
        e,
        u,
        2
      ), t !== null && wt(t, l, 2);
  }
  function kf(l) {
    var t = l.alternate;
    return l === tl || t !== null && t === tl;
  }
  function fr(l, t) {
    Za = Kf = !0;
    var e = l.pending;
    e === null ? t.next = t : (t.next = e.next, e.next = t), l.pending = t;
  }
  function ir(l, t, e) {
    if ((e & 4194048) !== 0) {
      var u = t.lanes;
      u &= l.pendingLanes, e |= u, t.lanes = e, Qt(l, e);
    }
  }
  var Pf = {
    readContext: _t,
    use: wf,
    useCallback: $l,
    useContext: $l,
    useEffect: $l,
    useImperativeHandle: $l,
    useLayoutEffect: $l,
    useInsertionEffect: $l,
    useMemo: $l,
    useReducer: $l,
    useRef: $l,
    useState: $l,
    useDebugValue: $l,
    useDeferredValue: $l,
    useTransition: $l,
    useSyncExternalStore: $l,
    useId: $l,
    useHostTransitionStatus: $l,
    useFormState: $l,
    useActionState: $l,
    useOptimistic: $l,
    useMemoCache: $l,
    useCacheRefresh: $l,
    useEffectEvent: $l
  }, cr = {
    readContext: _t,
    use: wf,
    useCallback: function(l, t) {
      return qt().memoizedState = [
        l,
        t === void 0 ? null : t
      ], l;
    },
    useContext: _t,
    useEffect: Ks,
    useImperativeHandle: function(l, t, e) {
      e = e != null ? e.concat([l]) : null, $f(
        4194308,
        4,
        Ws.bind(null, t, l),
        e
      );
    },
    useLayoutEffect: function(l, t) {
      return $f(4194308, 4, l, t);
    },
    useInsertionEffect: function(l, t) {
      $f(4, 2, l, t);
    },
    useMemo: function(l, t) {
      var e = qt();
      t = t === void 0 ? null : t;
      var u = l();
      if (ya) {
        C(!0);
        try {
          l();
        } finally {
          C(!1);
        }
      }
      return e.memoizedState = [u, t], u;
    },
    useReducer: function(l, t, e) {
      var u = qt();
      if (e !== void 0) {
        var a = e(t);
        if (ya) {
          C(!0);
          try {
            e(t);
          } finally {
            C(!1);
          }
        }
      } else a = t;
      return u.memoizedState = u.baseState = a, l = {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: l,
        lastRenderedState: a
      }, u.queue = l, l = l.dispatch = Jd.bind(
        null,
        tl,
        l
      ), [u.memoizedState, l];
    },
    useRef: function(l) {
      var t = qt();
      return l = { current: l }, t.memoizedState = l;
    },
    useState: function(l) {
      l = Gc(l);
      var t = l.queue, e = nr.bind(null, tl, t);
      return t.dispatch = e, [l.memoizedState, e];
    },
    useDebugValue: Lc,
    useDeferredValue: function(l, t) {
      var e = qt();
      return Qc(e, l, t);
    },
    useTransition: function() {
      var l = Gc(!1);
      return l = lr.bind(
        null,
        tl,
        l.queue,
        !0,
        !1
      ), qt().memoizedState = l, [!1, l];
    },
    useSyncExternalStore: function(l, t, e) {
      var u = tl, a = qt();
      if (al) {
        if (e === void 0)
          throw Error(s(407));
        e = e();
      } else {
        if (e = t(), Ul === null)
          throw Error(s(349));
        (rl & 127) !== 0 || Ns(u, t, e);
      }
      a.memoizedState = e;
      var n = { value: e, getSnapshot: t };
      return a.queue = n, Ks(Us.bind(null, u, n, l), [
        l
      ]), u.flags |= 2048, Ja(
        9,
        { destroy: void 0 },
        Cs.bind(
          null,
          u,
          n,
          e,
          t
        ),
        null
      ), e;
    },
    useId: function() {
      var l = qt(), t = Ul.identifierPrefix;
      if (al) {
        var e = Ge, u = qe;
        e = (u & ~(1 << 32 - I(u) - 1)).toString(32) + e, t = "_" + t + "R_" + e, e = Jf++, 0 < e && (t += "H" + e.toString(32)), t += "_";
      } else
        e = Xd++, t = "_" + t + "r_" + e.toString(32) + "_";
      return l.memoizedState = t;
    },
    useHostTransitionStatus: Zc,
    useFormState: js,
    useActionState: js,
    useOptimistic: function(l) {
      var t = qt();
      t.memoizedState = t.baseState = l;
      var e = {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: null,
        lastRenderedState: null
      };
      return t.queue = e, t = Kc.bind(
        null,
        tl,
        !0,
        e
      ), e.dispatch = t, [l, t];
    },
    useMemoCache: xc,
    useCacheRefresh: function() {
      return qt().memoizedState = Kd.bind(
        null,
        tl
      );
    },
    useEffectEvent: function(l) {
      var t = qt(), e = { impl: l };
      return t.memoizedState = e, function() {
        if ((Tl & 2) !== 0)
          throw Error(s(440));
        return e.impl.apply(void 0, arguments);
      };
    }
  }, or = {
    readContext: _t,
    use: wf,
    useCallback: Is,
    useContext: _t,
    useEffect: jc,
    useImperativeHandle: $s,
    useInsertionEffect: Fs,
    useLayoutEffect: ws,
    useMemo: ks,
    useReducer: Wf,
    useRef: Zs,
    useState: function() {
      return Wf(ou);
    },
    useDebugValue: Lc,
    useDeferredValue: function(l, t) {
      var e = ut();
      return Ps(
        e,
        Dl.memoizedState,
        l,
        t
      );
    },
    useTransition: function() {
      var l = Wf(ou)[0], t = ut().memoizedState;
      return [
        typeof l == "boolean" ? l : Ln(l),
        t
      ];
    },
    useSyncExternalStore: Rs,
    useId: ur,
    useHostTransitionStatus: Zc,
    useFormState: Ls,
    useActionState: Ls,
    useOptimistic: function(l, t) {
      var e = ut();
      return Bs(e, Dl, l, t);
    },
    useMemoCache: xc,
    useCacheRefresh: ar,
    useEffectEvent: Js
  }, Fd = {
    readContext: _t,
    use: wf,
    useCallback: Is,
    useContext: _t,
    useEffect: jc,
    useImperativeHandle: $s,
    useInsertionEffect: Fs,
    useLayoutEffect: ws,
    useMemo: ks,
    useReducer: qc,
    useRef: Zs,
    useState: function() {
      return qc(ou);
    },
    useDebugValue: Lc,
    useDeferredValue: function(l, t) {
      var e = ut();
      return Dl === null ? Qc(e, l, t) : Ps(
        e,
        Dl.memoizedState,
        l,
        t
      );
    },
    useTransition: function() {
      var l = qc(ou)[0], t = ut().memoizedState;
      return [
        typeof l == "boolean" ? l : Ln(l),
        t
      ];
    },
    useSyncExternalStore: Rs,
    useId: ur,
    useHostTransitionStatus: Zc,
    useFormState: Vs,
    useActionState: Vs,
    useOptimistic: function(l, t) {
      var e = ut();
      return Dl !== null ? Bs(e, Dl, l, t) : (e.baseState = l, [l, e.queue.dispatch]);
    },
    useMemoCache: xc,
    useCacheRefresh: ar,
    useEffectEvent: Js
  };
  function Jc(l, t, e, u) {
    t = l.memoizedState, e = e(u, t), e = e == null ? t : P({}, t, e), l.memoizedState = e, l.lanes === 0 && (l.updateQueue.baseState = e);
  }
  var Fc = {
    enqueueSetState: function(l, t, e) {
      l = l._reactInternals;
      var u = ne(), a = Nu(u);
      a.payload = t, e != null && (a.callback = e), t = Cu(l, a, u), t !== null && (wt(t, l, u), Yn(t, l, u));
    },
    enqueueReplaceState: function(l, t, e) {
      l = l._reactInternals;
      var u = ne(), a = Nu(u);
      a.tag = 1, a.payload = t, e != null && (a.callback = e), t = Cu(l, a, u), t !== null && (wt(t, l, u), Yn(t, l, u));
    },
    enqueueForceUpdate: function(l, t) {
      l = l._reactInternals;
      var e = ne(), u = Nu(e);
      u.tag = 2, t != null && (u.callback = t), t = Cu(l, u, e), t !== null && (wt(t, l, e), Yn(t, l, e));
    }
  };
  function sr(l, t, e, u, a, n, f) {
    return l = l.stateNode, typeof l.shouldComponentUpdate == "function" ? l.shouldComponentUpdate(u, n, f) : t.prototype && t.prototype.isPureReactComponent ? !Rn(e, u) || !Rn(a, n) : !0;
  }
  function rr(l, t, e, u) {
    l = t.state, typeof t.componentWillReceiveProps == "function" && t.componentWillReceiveProps(e, u), typeof t.UNSAFE_componentWillReceiveProps == "function" && t.UNSAFE_componentWillReceiveProps(e, u), t.state !== l && Fc.enqueueReplaceState(t, t.state, null);
  }
  function ga(l, t) {
    var e = t;
    if ("ref" in t) {
      e = {};
      for (var u in t)
        u !== "ref" && (e[u] = t[u]);
    }
    if (l = l.defaultProps) {
      e === t && (e = P({}, e));
      for (var a in l)
        e[a] === void 0 && (e[a] = l[a]);
    }
    return e;
  }
  function vr(l) {
    Df(l);
  }
  function dr(l) {
    console.error(l);
  }
  function mr(l) {
    Df(l);
  }
  function li(l, t) {
    try {
      var e = l.onUncaughtError;
      e(t.value, { componentStack: t.stack });
    } catch (u) {
      setTimeout(function() {
        throw u;
      });
    }
  }
  function yr(l, t, e) {
    try {
      var u = l.onCaughtError;
      u(e.value, {
        componentStack: e.stack,
        errorBoundary: t.tag === 1 ? t.stateNode : null
      });
    } catch (a) {
      setTimeout(function() {
        throw a;
      });
    }
  }
  function wc(l, t, e) {
    return e = Nu(e), e.tag = 3, e.payload = { element: null }, e.callback = function() {
      li(l, t);
    }, e;
  }
  function gr(l) {
    return l = Nu(l), l.tag = 3, l;
  }
  function hr(l, t, e, u) {
    var a = e.type.getDerivedStateFromError;
    if (typeof a == "function") {
      var n = u.value;
      l.payload = function() {
        return a(n);
      }, l.callback = function() {
        yr(t, e, u);
      };
    }
    var f = e.stateNode;
    f !== null && typeof f.componentDidCatch == "function" && (l.callback = function() {
      yr(t, e, u), typeof a != "function" && (Gu === null ? Gu = /* @__PURE__ */ new Set([this]) : Gu.add(this));
      var c = u.stack;
      this.componentDidCatch(u.value, {
        componentStack: c !== null ? c : ""
      });
    });
  }
  function wd(l, t, e, u, a) {
    if (e.flags |= 32768, u !== null && typeof u == "object" && typeof u.then == "function") {
      if (t = e.alternate, t !== null && ca(
        t,
        e,
        a,
        !0
      ), e = zt.current, e !== null) {
        switch (e.tag) {
          case 31:
          case 13:
          case 19:
            return Ht === null ? Ai() : e.alternate === null && Il === 0 && (Il = 3), e.flags &= -257, e.flags |= 65536, e.lanes = a, u === jf ? e.flags |= 16384 : (t = e.updateQueue, t === null ? e.updateQueue = /* @__PURE__ */ new Set([u]) : t.add(u), H0(l, u, a)), !1;
          case 22:
            return e.flags |= 65536, u === jf ? e.flags |= 16384 : (t = e.updateQueue, t === null ? (t = {
              transitions: null,
              markerInstances: null,
              retryQueue: /* @__PURE__ */ new Set([u])
            }, e.updateQueue = t) : (e = t.retryQueue, e === null ? t.retryQueue = /* @__PURE__ */ new Set([u]) : e.add(u)), H0(l, u, a)), !1;
        }
        throw Error(s(435, e.tag));
      }
      return H0(l, u, a), Ai(), !1;
    }
    if (al)
      return t = zt.current, t !== null ? ((t.flags & 65536) === 0 && (t.flags |= 256), t.flags |= 65536, t.lanes = a, u !== mc && (l = Error(s(422), { cause: u }), Un(ve(l, e)))) : (u !== mc && (t = Error(s(423), {
        cause: u
      }), Un(
        ve(t, e)
      )), l = l.current.alternate, l.flags |= 65536, a &= -a, l.lanes |= a, u = ve(u, e), a = wc(
        l.stateNode,
        u,
        a
      ), zc(l, a), Il !== 4 && (Il = 2)), !1;
    var n = Error(s(520), { cause: u });
    if (n = ve(n, e), $n === null ? $n = [n] : $n.push(n), Il !== 4 && (Il = 2), t === null) return !0;
    u = ve(u, e), e = t;
    do {
      switch (e.tag) {
        case 3:
          return e.flags |= 65536, l = a & -a, e.lanes |= l, l = wc(e.stateNode, u, l), zc(e, l), !1;
        case 1:
          if (t = e.type, n = e.stateNode, (e.flags & 128) === 0 && (typeof t.getDerivedStateFromError == "function" || n !== null && typeof n.componentDidCatch == "function" && (Gu === null || !Gu.has(n))))
            return e.flags |= 65536, a &= -a, e.lanes |= a, a = gr(a), hr(
              a,
              l,
              e,
              u
            ), zc(e, a), !1;
          break;
        case 22:
          if (e.memoizedState !== null)
            return e.flags |= 65536, !1;
      }
      e = e.return;
    } while (e !== null);
    return !1;
  }
  var Wc = Error(s(461)), rt = !1;
  function ht(l, t, e, u) {
    t.child = l === null ? As(t, null, e, u) : ma(
      t,
      l.child,
      e,
      u
    );
  }
  function Sr(l, t, e, u, a) {
    e = e.render;
    var n = t.ref;
    if ("ref" in u) {
      var f = {};
      for (var c in u)
        c !== "ref" && (f[c] = u[c]);
    } else f = u;
    return oa(t), u = Uc(
      l,
      t,
      e,
      f,
      n,
      a
    ), c = Hc(), l !== null && !rt ? (pc(l, t, a), su(l, t, a)) : (al && c && pf(t), t.flags |= 1, ht(l, t, u, a), t.child);
  }
  function Er(l, t, e, u, a) {
    if (l === null) {
      var n = e.type;
      return typeof n == "function" && !sc(n) && n.defaultProps === void 0 && e.compare === null ? (t.tag = 15, t.type = n, Tr(
        l,
        t,
        n,
        u,
        a
      )) : (l = Uf(
        e.type,
        null,
        u,
        t,
        t.mode,
        a
      ), l.ref = t.ref, l.return = t, t.child = l);
    }
    if (n = l.child, !u0(l, a)) {
      var f = n.memoizedProps;
      if (e = e.compare, e = e !== null ? e : Rn, e(f, u) && l.ref === t.ref)
        return su(l, t, a);
    }
    return t.flags |= 1, l = au(n, u), l.ref = t.ref, l.return = t, t.child = l;
  }
  function Tr(l, t, e, u, a) {
    if (l !== null) {
      var n = l.memoizedProps;
      if (Rn(n, u) && l.ref === t.ref)
        if (rt = !1, t.pendingProps = u = n, u0(l, a))
          (l.flags & 131072) !== 0 && (rt = !0);
        else
          return t.lanes = l.lanes, su(l, t, a);
    }
    return $c(
      l,
      t,
      e,
      u,
      a
    );
  }
  function Ar(l, t, e, u) {
    var a = u.children, n = l !== null ? l.memoizedState : null;
    if (l === null && t.stateNode === null && (t.stateNode = {
      _visibility: 1,
      _pendingMarkers: null,
      _retryCache: null,
      _transitions: null
    }), u.mode === "hidden") {
      if ((t.flags & 128) !== 0) {
        if (n = n !== null ? n.baseLanes | e : e, l !== null) {
          for (u = t.child = l.child, a = 0; u !== null; )
            a = a | u.lanes | u.childLanes, u = u.sibling;
          u = a & ~n;
        } else u = 0, t.child = null;
        return br(
          l,
          t,
          n,
          e,
          u
        );
      }
      if ((e & 536870912) !== 0)
        t.memoizedState = { baseLanes: 0, cachePool: null }, l !== null && Gf(
          t,
          n !== null ? n.cachePool : null
        ), n !== null ? zs(t, n) : Mc(), Os(t);
      else
        return u = t.lanes = 536870912, br(
          l,
          t,
          n !== null ? n.baseLanes | e : e,
          e,
          u
        );
    } else
      n !== null ? (Gf(t, n.cachePool), zs(t, n), pu(), t.memoizedState = null) : (l !== null && Gf(t, null), Mc(), pu());
    return ht(l, t, a, e), t.child;
  }
  function Vn(l, t) {
    return l !== null && l.tag === 22 || t.stateNode !== null || (t.stateNode = {
      _visibility: 1,
      _pendingMarkers: null,
      _retryCache: null,
      _transitions: null
    }), t.sibling;
  }
  function br(l, t, e, u, a) {
    var n = Tc();
    return n = n === null ? null : { parent: ot._currentValue, pool: n }, t.memoizedState = {
      baseLanes: e,
      cachePool: n
    }, l !== null && Gf(t, null), Mc(), Os(t), l !== null && ca(l, t, u, !0), t.childLanes = a, null;
  }
  function ti(l, t) {
    return t = ei(
      { mode: t.mode, children: t.children },
      l.mode
    ), t.ref = l.ref, l.child = t, t.return = l, t;
  }
  function _r(l, t, e) {
    return ma(t, l.child, null, e), l = ti(t, t.pendingProps), l.flags |= 2, te(t), t.memoizedState = null, l;
  }
  function Wd(l, t, e) {
    var u = t.pendingProps, a = (t.flags & 128) !== 0;
    if (t.flags &= -129, l === null) {
      if (al) {
        if (u.mode === "hidden")
          return l = ti(t, u), t.lanes = 536870912, l.memoizedState = { baseLanes: 0, cachePool: null }, Vn(null, l);
        if (Rc(t), (l = Bl) ? (l = Wv(
          l,
          ye
        ), l = l !== null && l.data === "&" ? l : null, l !== null && (t.memoizedState = {
          dehydrated: l,
          treeContext: _u !== null ? { id: qe, overflow: Ge } : null,
          retryLane: 536870912,
          hydrationErrors: null
        }, e = fs(l), e.return = t, t.child = e, St = t, Bl = null)) : l = null, l === null) throw Ou(t);
        return t.lanes = 536870912, null;
      }
      return ti(t, u);
    }
    var n = l.memoizedState;
    if (n !== null) {
      var f = n.dehydrated;
      if (Rc(t), a)
        if (t.flags & 256)
          t.flags &= -257, t = _r(
            l,
            t,
            e
          );
        else if (t.memoizedState !== null)
          t.child = l.child, t.flags |= 128, t = null;
        else throw Error(s(558));
      else if (rt || ca(l, t, e, !1), a = (e & l.childLanes) !== 0, rt || a) {
        if (Uu.current === null) {
          if (u = Ul, u !== null && (f = wl(u, e), f !== 0 && f !== n.retryLane))
            throw n.retryLane = f, aa(l, f), wt(u, l, f), Wc;
          Ai();
        }
        t = _r(
          l,
          t,
          e
        );
      } else
        l = n.treeContext, Bl = he(f.nextSibling), St = t, al = !0, zu = null, ye = !1, l !== null && os(t, l), t = ti(t, u), t.flags |= 134221824;
      return t;
    }
    return l = au(l.child, {
      mode: u.mode,
      children: u.children
    }), l.ref = t.ref, t.child = l, l.return = t, l;
  }
  function Fa(l, t) {
    var e = t.ref;
    if (e === null)
      l !== null && l.ref !== null && (t.flags |= 4194816);
    else {
      if (typeof e != "function" && typeof e != "object")
        throw Error(s(284));
      (l === null || l.ref !== e) && (t.flags |= 4194816);
    }
  }
  function $c(l, t, e, u, a) {
    return oa(t), e = Uc(
      l,
      t,
      e,
      u,
      void 0,
      a
    ), u = Hc(), l !== null && !rt ? (pc(l, t, a), su(l, t, a)) : (al && u && pf(t), t.flags |= 1, ht(l, t, e, a), t.child);
  }
  function zr(l, t, e, u, a, n) {
    return oa(t), t.updateQueue = null, e = Ds(
      t,
      u,
      e,
      a
    ), Ms(l), u = Hc(), l !== null && !rt ? (pc(l, t, n), su(l, t, n)) : (al && u && pf(t), t.flags |= 1, ht(l, t, e, n), t.child);
  }
  function Or(l, t, e, u, a) {
    if (oa(t), t.stateNode === null) {
      var n = qa, f = e.contextType;
      typeof f == "object" && f !== null && (n = _t(f)), n = new e(u, n), t.memoizedState = n.state !== null && n.state !== void 0 ? n.state : null, n.updater = Fc, t.stateNode = n, n._reactInternals = t, n = t.stateNode, n.props = u, n.state = t.memoizedState, n.refs = {}, bc(t), f = e.contextType, n.context = typeof f == "object" && f !== null ? _t(f) : qa, n.state = t.memoizedState, f = e.getDerivedStateFromProps, typeof f == "function" && (Jc(
        t,
        e,
        f,
        u
      ), n.state = t.memoizedState), typeof e.getDerivedStateFromProps == "function" || typeof n.getSnapshotBeforeUpdate == "function" || typeof n.UNSAFE_componentWillMount != "function" && typeof n.componentWillMount != "function" || (f = n.state, typeof n.componentWillMount == "function" && n.componentWillMount(), typeof n.UNSAFE_componentWillMount == "function" && n.UNSAFE_componentWillMount(), f !== n.state && Fc.enqueueReplaceState(n, n.state, null), Gn(t, u, n, a), qn(), n.state = t.memoizedState), typeof n.componentDidMount == "function" && (t.flags |= 4194308), u = !0;
    } else if (l === null) {
      n = t.stateNode;
      var c = t.memoizedProps, v = ga(e, c);
      n.props = v;
      var S = n.context, A = e.contextType;
      f = qa, typeof A == "object" && A !== null && (f = _t(A));
      var z = e.getDerivedStateFromProps;
      A = typeof z == "function" || typeof n.getSnapshotBeforeUpdate == "function", c = t.pendingProps !== c, A || typeof n.UNSAFE_componentWillReceiveProps != "function" && typeof n.componentWillReceiveProps != "function" || (c || S !== f) && rr(
        t,
        n,
        u,
        f
      ), Ru = !1;
      var g = t.memoizedState;
      n.state = g, Gn(t, u, n, a), qn(), S = t.memoizedState, c || g !== S || Ru ? (typeof z == "function" && (Jc(
        t,
        e,
        z,
        u
      ), S = t.memoizedState), (v = Ru || sr(
        t,
        e,
        v,
        u,
        g,
        S,
        f
      )) ? (A || typeof n.UNSAFE_componentWillMount != "function" && typeof n.componentWillMount != "function" || (typeof n.componentWillMount == "function" && n.componentWillMount(), typeof n.UNSAFE_componentWillMount == "function" && n.UNSAFE_componentWillMount()), typeof n.componentDidMount == "function" && (t.flags |= 4194308)) : (typeof n.componentDidMount == "function" && (t.flags |= 4194308), t.memoizedProps = u, t.memoizedState = S), n.props = u, n.state = S, n.context = f, u = v) : (typeof n.componentDidMount == "function" && (t.flags |= 4194308), u = !1);
    } else {
      n = t.stateNode, _c(l, t), f = t.memoizedProps, A = ga(e, f), n.props = A, z = t.pendingProps, g = n.context, S = e.contextType, v = qa, typeof S == "object" && S !== null && (v = _t(S)), c = e.getDerivedStateFromProps, (S = typeof c == "function" || typeof n.getSnapshotBeforeUpdate == "function") || typeof n.UNSAFE_componentWillReceiveProps != "function" && typeof n.componentWillReceiveProps != "function" || (f !== z || g !== v) && rr(
        t,
        n,
        u,
        v
      ), Ru = !1, g = t.memoizedState, n.state = g, Gn(t, u, n, a), qn();
      var T = t.memoizedState;
      f !== z || g !== T || Ru || l !== null && l.dependencies !== null && Yf(l.dependencies) ? (typeof c == "function" && (Jc(
        t,
        e,
        c,
        u
      ), T = t.memoizedState), (A = Ru || sr(
        t,
        e,
        A,
        u,
        g,
        T,
        v
      ) || l !== null && l.dependencies !== null && Yf(l.dependencies)) ? (S || typeof n.UNSAFE_componentWillUpdate != "function" && typeof n.componentWillUpdate != "function" || (typeof n.componentWillUpdate == "function" && n.componentWillUpdate(u, T, v), typeof n.UNSAFE_componentWillUpdate == "function" && n.UNSAFE_componentWillUpdate(
        u,
        T,
        v
      )), typeof n.componentDidUpdate == "function" && (t.flags |= 4), typeof n.getSnapshotBeforeUpdate == "function" && (t.flags |= 1024)) : (typeof n.componentDidUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 4), typeof n.getSnapshotBeforeUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 1024), t.memoizedProps = u, t.memoizedState = T), n.props = u, n.state = T, n.context = v, u = A) : (typeof n.componentDidUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 4), typeof n.getSnapshotBeforeUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 1024), u = !1);
    }
    return n = u, Fa(l, t), u = (t.flags & 128) !== 0, n || u ? (n = t.stateNode, e = u && typeof e.getDerivedStateFromError != "function" ? null : n.render(), t.flags |= 1, l !== null && u ? (t.child = ma(
      t,
      l.child,
      null,
      a
    ), t.child = ma(
      t,
      null,
      e,
      a
    )) : ht(l, t, e, a), t.memoizedState = n.state, l = t.child) : l = su(
      l,
      t,
      a
    ), l;
  }
  function Mr(l, t, e, u) {
    return fa(), t.flags |= 256, ht(l, t, e, u), t.child;
  }
  var Ic = {
    dehydrated: null,
    treeContext: null,
    retryLane: 0,
    hydrationErrors: null
  };
  function kc(l) {
    return { baseLanes: l, cachePool: ys() };
  }
  function Pc(l, t, e) {
    return l = l !== null ? l.childLanes & ~e : 0, t && (l |= ae), l;
  }
  function Dr(l, t, e) {
    var u = t.pendingProps, a = !1, n = (t.flags & 128) !== 0, f;
    if ((f = n) || (f = l !== null && l.memoizedState === null ? !1 : (Ot.current & 2) !== 0), f && (a = !0, t.flags &= -129), f = (t.flags & 32) !== 0, t.flags &= -33, l === null) {
      if (al) {
        if (a ? Hu(t) : pu(), (l = Bl) ? (l = Wv(
          l,
          ye
        ), l = l !== null && l.data !== "&" ? l : null, l !== null && (t.memoizedState = {
          dehydrated: l,
          treeContext: _u !== null ? { id: qe, overflow: Ge } : null,
          retryLane: 536870912,
          hydrationErrors: null
        }, e = fs(l), e.return = t, t.child = e, St = t, Bl = null)) : l = null, l === null) throw Ou(t);
        return k0(l) ? t.lanes = 32 : t.lanes = 536870912, null;
      }
      return n = u.children, u = u.fallback, a ? (pu(), a = t.mode, n = ei(
        { mode: "hidden", children: n },
        a
      ), u = na(
        u,
        a,
        e,
        null
      ), n.return = t, u.return = t, n.sibling = u, t.child = n, u = t.child, u.memoizedState = kc(e), u.childLanes = Pc(
        l,
        f,
        e
      ), t.memoizedState = Ic, Vn(null, u)) : (Hu(t), l0(t, n));
    }
    var c = l.memoizedState;
    if (c !== null) {
      var v = c.dehydrated;
      if (v !== null)
        return $d(
          l,
          t,
          n,
          f,
          u,
          v,
          c,
          e
        );
    }
    return a ? (pu(), a = u.fallback, n = t.mode, c = l.child, v = c.sibling, u = au(c, {
      mode: "hidden",
      children: u.children
    }), u.subtreeFlags = c.subtreeFlags & 1206910976, v !== null ? a = au(v, a) : (a = na(
      a,
      n,
      e,
      null
    ), a.flags |= 2), a.return = t, u.return = t, u.sibling = a, t.child = u, Vn(null, u), u = t.child, a = l.child.memoizedState, a === null ? a = kc(e) : (n = a.cachePool, n !== null ? (c = ot._currentValue, n = n.parent !== c ? { parent: c, pool: c } : n) : n = ys(), a = {
      baseLanes: a.baseLanes | e,
      cachePool: n
    }), u.memoizedState = a, u.childLanes = Pc(
      l,
      f,
      e
    ), t.memoizedState = Ic, Vn(l.child, u)) : (Hu(t), e = l.child, l = e.sibling, e = au(e, {
      mode: "visible",
      children: u.children
    }), e.return = t, e.sibling = null, l !== null && (f = t.deletions, f === null ? (t.deletions = [l], t.flags |= 16) : f.push(l)), t.child = e, t.memoizedState = null, e);
  }
  function l0(l, t) {
    return t = ei(
      { mode: "visible", children: t },
      l.mode
    ), t.return = l, l.child = t;
  }
  function ei(l, t) {
    return l = Zt(22, l, null, t), l.lanes = 0, l;
  }
  function ui(l, t, e) {
    return ma(t, l.child, null, e), l = l0(
      t,
      t.pendingProps.children
    ), l.flags |= 2, t.memoizedState = null, l;
  }
  function $d(l, t, e, u, a, n, f, c) {
    if (e)
      return t.flags & 256 ? (Hu(t), t.flags &= -257, ui(
        l,
        t,
        c
      )) : t.memoizedState !== null ? (pu(), t.child = l.child, t.flags |= 128, null) : (pu(), n = a.fallback, f = t.mode, a = ei(
        { mode: "visible", children: a.children },
        f
      ), n = na(
        n,
        f,
        c,
        null
      ), n.flags |= 2, a.return = t, n.return = t, a.sibling = n, t.child = a, ma(t, l.child, null, c), a = t.child, a.memoizedState = kc(c), a.childLanes = Pc(
        l,
        u,
        c
      ), t.memoizedState = Ic, Vn(null, a));
    if (Hu(t), k0(n)) {
      if (u = n.nextSibling && n.nextSibling.dataset, u) var v = u.dgst;
      return u = v, u !== "" && (a = Error(s(419)), a.stack = "", a.digest = u, Un({ value: a, source: null, stack: null })), ui(
        l,
        t,
        c
      );
    }
    if (rt || ca(l, t, c, !1), u = (c & l.childLanes) !== 0, rt || u) {
      if (Uu.current !== null)
        return ui(
          l,
          t,
          c
        );
      if (u = Ul, u !== null && (a = wl(
        u,
        c
      ), a !== 0 && a !== f.retryLane))
        throw f.retryLane = a, aa(l, a), wt(u, l, a), Wc;
      return I0(n) || Ai(), ui(
        l,
        t,
        c
      );
    }
    return I0(n) ? (t.flags |= 192, t.child = l.child, null) : (l = f.treeContext, Bl = he(n.nextSibling), St = t, al = !0, zu = null, ye = !1, l !== null && os(t, l), t = l0(
      t,
      a.children
    ), t.flags |= 134221824, t);
  }
  function Rr(l, t, e) {
    l.lanes |= t;
    var u = l.alternate;
    u !== null && (u.lanes |= t), xf(l.return, t, e);
  }
  function Nr(l) {
    for (var t = null; l !== null; ) {
      var e = l.alternate;
      e !== null && Zf(e) === null && (t = l), l = l.sibling;
    }
    return t;
  }
  function ai(l, t, e, u, a, n) {
    var f = l.memoizedState;
    f === null ? l.memoizedState = {
      isBackwards: t,
      rendering: null,
      renderingStartTime: 0,
      last: u,
      tail: e,
      tailMode: a,
      treeForkCount: n
    } : (f.isBackwards = t, f.rendering = null, f.renderingStartTime = 0, f.last = u, f.tail = e, f.tailMode = a, f.treeForkCount = n);
  }
  function t0(l) {
    var t = l.child;
    for (l.child = null; t !== null; ) {
      var e = t.sibling;
      t.sibling = l.child, l.child = t, t = e;
    }
  }
  function e0(l, t, e) {
    var u = t.pendingProps, a = u.revealOrder, n = u.tail;
    u = u.children;
    var f = Ot.current;
    if (t.flags & 128)
      return Xn(t, f), null;
    var c = (f & 2) !== 0;
    if (c ? (f = f & 1 | 2, t.flags |= 128) : f &= 1, Xn(t, f), a === "backwards" && l !== null ? (t0(l), ht(l, t, u, e), t0(l)) : ht(l, t, u, e), u = al ? Cn : 0, !c && l !== null && (l.flags & 128) !== 0)
      l: for (l = t.child; l !== null; ) {
        if (l.tag === 13)
          l.memoizedState !== null && Rr(l, e, t);
        else if (l.tag === 19)
          Rr(l, e, t);
        else if (l.child !== null) {
          l.child.return = l, l = l.child;
          continue;
        }
        if (l === t) break l;
        for (; l.sibling === null; ) {
          if (l.return === null || l.return === t)
            break l;
          l = l.return;
        }
        l.sibling.return = l.return, l = l.sibling;
      }
    switch (a) {
      case "backwards":
        e = Nr(t.child), e === null ? (a = t.child, t.child = null) : (a = e.sibling, e.sibling = null, t0(t)), ai(
          t,
          !0,
          a,
          null,
          n,
          u
        );
        break;
      case "unstable_legacy-backwards":
        for (e = null, a = t.child, t.child = null; a !== null; ) {
          if (l = a.alternate, l !== null && Zf(l) === null) {
            t.child = a;
            break;
          }
          l = a.sibling, a.sibling = e, e = a, a = l;
        }
        ai(
          t,
          !0,
          e,
          null,
          n,
          u
        );
        break;
      case "together":
        ai(
          t,
          !1,
          null,
          null,
          void 0,
          u
        );
        break;
      case "independent":
        t.memoizedState = null;
        break;
      default:
        e = Nr(t.child), e === null ? (a = t.child, t.child = null) : (a = e.sibling, e.sibling = null), ai(
          t,
          !1,
          a,
          e,
          n,
          u
        );
    }
    return t.child;
  }
  function Cr(l, t, e) {
    var u = t.pendingProps;
    return Mu(t, t.type, u.value), ht(l, t, u.children, e), t.child;
  }
  function su(l, t, e) {
    if (l !== null && (t.dependencies = l.dependencies), qu |= t.lanes, (e & t.childLanes) === 0)
      if (l !== null) {
        if (ca(
          l,
          t,
          e,
          !1
        ), (e & t.childLanes) === 0)
          return null;
      } else return null;
    if (l !== null && t.child !== l.child)
      throw Error(s(153));
    if (t.child !== null) {
      for (l = t.child, e = au(l, l.pendingProps), t.child = e, e.return = t; l.sibling !== null; )
        l = l.sibling, e = e.sibling = au(l, l.pendingProps), e.return = t;
      e.sibling = null;
    }
    return t.child;
  }
  function u0(l, t) {
    return (l.lanes & t) !== 0 ? !0 : (l = l.dependencies, !!(l !== null && Yf(l)));
  }
  function Id(l, t, e) {
    switch (t.tag) {
      case 3:
        We(t, t.stateNode.containerInfo), Mu(t, ot, l.memoizedState.cache), fa();
        break;
      case 27:
      case 5:
        ba(t);
        break;
      case 4:
        We(t, t.stateNode.containerInfo);
        break;
      case 10:
        Mu(
          t,
          t.type,
          t.memoizedProps.value
        );
        break;
      case 31:
        if (t.memoizedState !== null)
          return t.flags |= 128, Rc(t), null;
        break;
      case 13:
        var u = t.memoizedState;
        if (u !== null) {
          if (u.dehydrated !== null)
            return Hu(t), t.flags |= 128, null;
          u = ca(
            l,
            t,
            e,
            !1
          );
          var a = t.child.childLanes;
          return u || (e & a) !== 0 ? Dr(l, t, e) : (Hu(t), l = su(
            l,
            t,
            e
          ), l !== null ? l.sibling : null);
        }
        Hu(t);
        break;
      case 19:
        if (t.flags & 128)
          return e0(
            l,
            t,
            e
          );
        if (a = (l.flags & 128) !== 0, u = (e & t.childLanes) !== 0, u || (ca(
          l,
          t,
          e,
          !1
        ), u = (e & t.childLanes) !== 0), a) {
          if (u)
            return e0(
              l,
              t,
              e
            );
          t.flags |= 128;
        }
        if (a = t.memoizedState, a !== null && (a.rendering = null, a.tail = null, a.lastEffect = null), Xn(t, Ot.current), u) break;
        return null;
      case 22:
        return t.lanes = 0, Ar(
          l,
          t,
          e,
          t.pendingProps
        );
      case 24:
        Mu(t, ot, l.memoizedState.cache);
    }
    return su(l, t, e);
  }
  function Ur(l, t, e) {
    if (l !== null)
      if (l.memoizedProps !== t.pendingProps)
        rt = !0;
      else {
        if (!u0(l, e) && (t.flags & 128) === 0)
          return rt = !1, Id(
            l,
            t,
            e
          );
        rt = (l.flags & 131072) !== 0;
      }
    else
      rt = !1, al && (t.flags & 1048576) !== 0 && cs(t, Cn, t.index);
    switch (t.lanes = 0, t.tag) {
      case 16:
        l: {
          var u = t.pendingProps;
          if (l = va(t.elementType), t.type = l, typeof l == "function")
            sc(l) ? (u = ga(l, u), t.tag = 1, t = Or(
              null,
              t,
              l,
              u,
              e
            )) : (t.tag = 0, t = $c(
              null,
              t,
              l,
              u,
              e
            ));
          else {
            if (l != null) {
              var a = l.$$typeof;
              if (a === N) {
                t.tag = 11, t = Sr(
                  null,
                  t,
                  l,
                  u,
                  e
                );
                break l;
              } else if (a === yl) {
                t.tag = 14, t = Er(
                  null,
                  t,
                  l,
                  u,
                  e
                );
                break l;
              } else if (a === Kl) {
                t.tag = 10, t.type = l, t = Cr(
                  null,
                  t,
                  e
                );
                break l;
              }
            }
            throw t = ol(l) || l, Error(s(306, t, ""));
          }
        }
        return t;
      case 0:
        return $c(
          l,
          t,
          t.type,
          t.pendingProps,
          e
        );
      case 1:
        return u = t.type, a = ga(
          u,
          t.pendingProps
        ), Or(
          l,
          t,
          u,
          a,
          e
        );
      case 3:
        l: {
          if (We(
            t,
            t.stateNode.containerInfo
          ), l === null) throw Error(s(387));
          u = t.pendingProps;
          var n = t.memoizedState;
          a = n.element, _c(l, t), Gn(t, u, null, e);
          var f = t.memoizedState;
          if (u = f.cache, Mu(t, ot, u), u !== n.cache && hc(
            t,
            [ot],
            e,
            !0
          ), qn(), u = f.element, n.isDehydrated)
            if (n = {
              element: u,
              isDehydrated: !1,
              cache: f.cache
            }, t.updateQueue.baseState = n, t.memoizedState = n, t.flags & 256) {
              t = Mr(
                l,
                t,
                u,
                e
              );
              break l;
            } else if (u !== a) {
              a = ve(
                Error(s(424)),
                t
              ), Un(a), t = Mr(
                l,
                t,
                u,
                e
              );
              break l;
            } else {
              switch (l = t.stateNode.containerInfo, l.nodeType) {
                case 9:
                  l = l.body;
                  break;
                default:
                  l = l.nodeName === "HTML" ? l.ownerDocument.body : l;
              }
              for (Bl = he(l.firstChild), St = t, al = !0, zu = null, ye = !0, e = As(
                t,
                null,
                u,
                e
              ), t.child = e; e; )
                e.flags = e.flags & -3 | 134221824, e = e.sibling;
            }
          else {
            if (fa(), u === a) {
              t = su(
                l,
                t,
                e
              );
              break l;
            }
            ht(l, t, u, e);
          }
          t = t.child;
        }
        return t;
      case 26:
        return Fa(l, t), l === null ? (e = e1(
          t.type,
          null,
          t.pendingProps,
          null
        )) ? t.memoizedState = e : al || (t.stateNode = xv(
          t.type,
          t.pendingProps,
          Te.current,
          t
        )) : t.memoizedState = e1(
          t.type,
          l.memoizedProps,
          t.pendingProps,
          l.memoizedState
        ), null;
      case 27:
        return ba(t), l === null && al && (u = t.stateNode = kv(
          t.type,
          t.pendingProps,
          Te.current
        ), St = t, ye = !0, a = Bl, Lu(t.type) ? (P0 = a, Bl = he(u.firstChild)) : Bl = a), ht(
          l,
          t,
          t.pendingProps.children,
          e
        ), Fa(l, t), l === null && (t.flags |= 4194304), t.child;
      case 5:
        return l === null && al && ((a = u = Bl) && (u = Km(
          u,
          t.type,
          t.pendingProps,
          ye
        ), u !== null ? (t.stateNode = u, St = t, Bl = he(u.firstChild), ye = !1, a = !0) : a = !1), a || Ou(t)), ba(t), a = t.type, n = t.pendingProps, f = l !== null ? l.memoizedProps : null, u = n.children, Z0(a, n) ? u = null : f !== null && Z0(a, f) && (t.flags |= 32), t.memoizedState !== null && (a = Uc(
          l,
          t,
          jd,
          null,
          null,
          e
        ), vn._currentValue = a), Fa(l, t), ht(l, t, u, e), t.child;
      case 6:
        return l === null && al && ((l = e = Bl) && (e = Jm(
          e,
          t.pendingProps,
          ye
        ), e !== null ? (t.stateNode = e, St = t, Bl = null, l = !0) : l = !1), l || Ou(t)), null;
      case 13:
        return Dr(l, t, e);
      case 4:
        return We(
          t,
          t.stateNode.containerInfo
        ), u = t.pendingProps, l === null ? t.child = ma(
          t,
          null,
          u,
          e
        ) : ht(l, t, u, e), t.child;
      case 11:
        return Sr(
          l,
          t,
          t.type,
          t.pendingProps,
          e
        );
      case 7:
        return u = t.pendingProps, Fa(l, t), ht(l, t, u, e), t.child;
      case 8:
        return ht(
          l,
          t,
          t.pendingProps.children,
          e
        ), t.child;
      case 12:
        return ht(
          l,
          t,
          t.pendingProps.children,
          e
        ), t.child;
      case 10:
        return Cr(l, t, e);
      case 9:
        return a = t.type._context, u = t.pendingProps.children, oa(t), a = _t(a), u = u(a), t.flags |= 1, ht(l, t, u, e), t.child;
      case 14:
        return Er(
          l,
          t,
          t.type,
          t.pendingProps,
          e
        );
      case 15:
        return Tr(
          l,
          t,
          t.type,
          t.pendingProps,
          e
        );
      case 19:
        return e0(l, t, e);
      case 31:
        return Wd(l, t, e);
      case 22:
        return Ar(
          l,
          t,
          e,
          t.pendingProps
        );
      case 24:
        return oa(t), u = _t(ot), l === null ? (a = Tc(), a === null && (a = Ul, n = Sc(), a.pooledCache = n, n.refCount++, n !== null && (a.pooledCacheLanes |= e), a = n), t.memoizedState = { parent: u, cache: a }, bc(t), Mu(t, ot, a)) : ((l.lanes & e) !== 0 && (_c(l, t), Gn(t, null, null, e), qn()), a = l.memoizedState, n = t.memoizedState, a.parent !== u ? (a = { parent: u, cache: u }, t.memoizedState = a, t.lanes === 0 && (t.memoizedState = t.updateQueue.baseState = a), Mu(t, ot, u)) : (u = n.cache, Mu(t, ot, u), u !== a.cache && hc(
          t,
          [ot],
          e,
          !0
        ))), ht(
          l,
          t,
          t.pendingProps.children,
          e
        ), t.child;
      case 30:
        return t.stateNode === null && (t.stateNode = {
          autoName: null,
          paired: null,
          clones: null,
          ref: null
        }), u = t.pendingProps, u.name != null && u.name !== "auto" ? t.flags |= l === null ? 18882560 : 18874368 : al && pf(t), l !== null && l.memoizedProps.name !== u.name ? t.flags |= 4194816 : Fa(l, t), ht(l, t, u.children, e), t.child;
      case 29:
        throw t.pendingProps;
    }
    throw Error(s(156, t.tag));
  }
  function ru(l) {
    l.flags |= 4;
  }
  function a0(l, t, e, u, a) {
    var n;
    if ((n = (l.mode & 32) !== 0) && (n = e === null ? f1(t, u) : f1(t, u) && (u.src !== e.src || u.srcSet !== e.srcSet)), n) {
      if (l.flags |= 16777216, (a & 335544128) === a)
        if (l.stateNode.complete) l.flags |= 8192;
        else if (vv()) l.flags |= 8192;
        else
          throw da = jf, Ac;
    } else l.flags &= -16777217;
  }
  function Hr(l, t) {
    if (t.type !== "stylesheet" || (t.state.loading & 4) !== 0)
      l.flags &= -16777217;
    else if (l.flags |= 16777216, !i1(t))
      if (vv()) l.flags |= 8192;
      else
        throw da = jf, Ac;
  }
  function ni(l, t) {
    t !== null && (l.flags |= 4), l.flags & 16384 && (t = l.tag !== 22 ? nt() : 536870912, l.lanes |= t, ka |= t);
  }
  function Zn(l, t) {
    if (!al)
      switch (l.tailMode) {
        case "visible":
          break;
        case "collapsed":
          for (var e = l.tail, u = null; e !== null; )
            e.alternate !== null && (u = e), e = e.sibling;
          u === null ? t || l.tail === null ? l.tail = null : l.tail.sibling = null : u.sibling = null;
          break;
        default:
          for (t = l.tail, e = null; t !== null; )
            t.alternate !== null && (e = t), t = t.sibling;
          e === null ? l.tail = null : e.sibling = null;
      }
  }
  function xl(l) {
    var t = l.alternate !== null && l.alternate.child === l.child, e = 0, u = 0;
    if (t)
      for (var a = l.child; a !== null; )
        e |= a.lanes | a.childLanes, u |= a.subtreeFlags & 1206910976, u |= a.flags & 1206910976, a.return = l, a = a.sibling;
    else
      for (a = l.child; a !== null; )
        e |= a.lanes | a.childLanes, u |= a.subtreeFlags, u |= a.flags, a.return = l, a = a.sibling;
    return l.subtreeFlags |= u, l.childLanes = e, t;
  }
  function kd(l, t, e) {
    var u = t.pendingProps;
    switch (dc(t), t.tag) {
      case 16:
      case 15:
      case 0:
      case 11:
      case 7:
      case 8:
      case 12:
      case 9:
      case 14:
        return xl(t), null;
      case 1:
        return xl(t), null;
      case 3:
        return e = t.stateNode, u = null, l !== null && (u = l.memoizedState.cache), t.memoizedState.cache !== u && (t.flags |= 2048), iu(ot), $e(), e.pendingContext && (e.context = e.pendingContext, e.pendingContext = null), (l === null || l.child === null) && (ja(t) ? ru(t) : l === null || l.memoizedState.isDehydrated && (t.flags & 256) === 0 || (t.flags |= 1024, yc())), xl(t), null;
      case 26:
        var a = t.type, n = t.memoizedState;
        return l === null ? (ru(t), n !== null ? (xl(t), Hr(t, n)) : (xl(t), a0(
          t,
          a,
          null,
          u,
          e
        ))) : n ? n !== l.memoizedState ? (ru(t), xl(t), Hr(t, n)) : (xl(t), t.flags &= -16777217) : (l = l.memoizedProps, l !== u && ru(t), xl(t), a0(
          t,
          a,
          l,
          u,
          e
        )), null;
      case 27:
        if (yu(t), e = Te.current, a = t.type, l !== null && t.stateNode != null)
          l.memoizedProps !== u && ru(t);
        else {
          if (!u) {
            if (t.stateNode === null)
              throw Error(s(166));
            return xl(t), t.subtreeFlags &= -33554433, null;
          }
          l = pl.current, ja(t) ? ss(t) : (l = kv(a, u, e), t.stateNode = l, ru(t));
        }
        return xl(t), t.subtreeFlags &= -33554433, null;
      case 5:
        if (yu(t), a = t.type, l !== null && t.stateNode != null)
          l.memoizedProps !== u && ru(t);
        else {
          if (!u) {
            if (t.stateNode === null)
              throw Error(s(166));
            return xl(t), t.subtreeFlags &= -33554433, null;
          }
          if (n = pl.current, ja(t))
            ss(t);
          else {
            var f = tf(
              Te.current
            );
            switch (n) {
              case 1:
                n = f.createElementNS(
                  "http://www.w3.org/2000/svg",
                  a
                );
                break;
              case 2:
                n = f.createElementNS(
                  "http://www.w3.org/1998/Math/MathML",
                  a
                );
                break;
              default:
                switch (a) {
                  case "svg":
                    n = f.createElementNS(
                      "http://www.w3.org/2000/svg",
                      a
                    );
                    break;
                  case "math":
                    n = f.createElementNS(
                      "http://www.w3.org/1998/Math/MathML",
                      a
                    );
                    break;
                  case "script":
                    n = f.createElement("div"), n.innerHTML = "<script><\/script>", n = n.removeChild(
                      n.firstChild
                    );
                    break;
                  case "select":
                    n = typeof u.is == "string" ? f.createElement("select", {
                      is: u.is
                    }) : f.createElement("select"), u.multiple ? n.multiple = !0 : u.size && (n.size = u.size);
                    break;
                  default:
                    n = typeof u.is == "string" ? f.createElement(a, { is: u.is }) : f.createElement(a);
                }
            }
            n[ml] = t, n[El] = u;
            l: for (f = t.child; f !== null; ) {
              if (f.tag === 5 || f.tag === 6)
                n.appendChild(f.stateNode);
              else if (f.tag !== 4 && f.tag !== 27 && f.child !== null) {
                f.child.return = f, f = f.child;
                continue;
              }
              if (f === t) break l;
              for (; f.sibling === null; ) {
                if (f.return === null || f.return === t)
                  break l;
                f = f.return;
              }
              f.sibling.return = f.return, f = f.sibling;
            }
            t.stateNode = n;
            l: switch (Dt(n, a, u), a) {
              case "button":
              case "input":
              case "select":
              case "textarea":
                u = !!u.autoFocus;
                break l;
              case "img":
                u = !0;
                break l;
              default:
                u = !1;
            }
            u && ru(t);
          }
        }
        return xl(t), t.subtreeFlags &= -33554433, a0(
          t,
          t.type,
          l === null ? null : l.memoizedProps,
          t.pendingProps,
          e
        ), null;
      case 6:
        if (l && t.stateNode != null)
          l.memoizedProps !== u && ru(t);
        else {
          if (typeof u != "string" && t.stateNode === null)
            throw Error(s(166));
          if (l = Te.current, ja(t)) {
            if (l = t.stateNode, e = t.memoizedProps, u = null, a = St, a !== null)
              switch (a.tag) {
                case 27:
                case 5:
                  u = a.memoizedProps;
              }
            l[ml] = t, l = !!(l.nodeValue === e || u !== null && u.suppressHydrationWarning === !0 || Uv(l.nodeValue, e)), l || Ou(t, !0);
          } else
            l = tf(l).createTextNode(
              u
            ), l[ml] = t, t.stateNode = l;
        }
        return xl(t), null;
      case 31:
        if (e = t.memoizedState, l === null || l.memoizedState !== null) {
          if (u = ja(t), e !== null) {
            if (l === null) {
              if (!u) throw Error(s(318));
              if (l = t.memoizedState, l = l !== null ? l.dehydrated : null, !l) throw Error(s(557));
              l[ml] = t;
            } else
              fa(), (t.flags & 128) === 0 && (t.memoizedState = null), t.flags |= 4;
            xl(t), l = !1;
          } else
            e = yc(), l !== null && l.memoizedState !== null && (l.memoizedState.hydrationErrors = e), l = !0;
          if (!l)
            return t.flags & 256 ? (te(t), t) : (te(t), null);
          if ((t.flags & 128) !== 0)
            throw Error(s(558));
        }
        return xl(t), null;
      case 13:
        if (u = t.memoizedState, l === null || l.memoizedState !== null && l.memoizedState.dehydrated !== null) {
          if (a = ja(t), u !== null && u.dehydrated !== null) {
            if (l === null) {
              if (!a) throw Error(s(318));
              if (a = t.memoizedState, a = a !== null ? a.dehydrated : null, !a) throw Error(s(317));
              a[ml] = t;
            } else
              fa(), (t.flags & 128) === 0 && (t.memoizedState = null), t.flags |= 4;
            xl(t), a = !1;
          } else
            a = yc(), l !== null && l.memoizedState !== null && (l.memoizedState.hydrationErrors = a), a = !0;
          if (!a)
            return t.flags & 256 ? (te(t), t) : (te(t), null);
        }
        return te(t), (t.flags & 128) !== 0 ? (t.lanes = e, t) : (e = u !== null, l = l !== null && l.memoizedState !== null, e && (u = t.child, a = null, u.alternate !== null && u.alternate.memoizedState !== null && u.alternate.memoizedState.cachePool !== null && (a = u.alternate.memoizedState.cachePool.pool), n = null, u.memoizedState !== null && u.memoizedState.cachePool !== null && (n = u.memoizedState.cachePool.pool), n !== a && (u.flags |= 2048)), e !== l && e && (t.child.flags |= 8192), ni(t, t.updateQueue), xl(t), null);
      case 4:
        return $e(), l === null && X0(t.stateNode.containerInfo), t.flags |= 67108864, xl(t), null;
      case 10:
        return iu(t.type), xl(t), null;
      case 19:
        if (Nc(t), u = t.memoizedState, u === null) return xl(t), null;
        if (a = (t.flags & 128) !== 0, n = u.rendering, n === null)
          if (a) Zn(u, !1);
          else {
            if (Il !== 0 || l !== null && (l.flags & 128) !== 0)
              for (l = t.child; l !== null; ) {
                if (n = Zf(l), n !== null) {
                  for (t.flags |= 128, Zn(u, !1), l = n.updateQueue, t.updateQueue = l, ni(t, l), t.subtreeFlags = 0, l = e, e = t.child; e !== null; )
                    ns(e, l), e = e.sibling;
                  return Xn(
                    t,
                    Ot.current & 1 | 2
                  ), al && nu(t, u.treeForkCount), t.child;
                }
                l = l.sibling;
              }
            u.tail !== null && Ct() > hi && (t.flags |= 128, a = !0, Zn(u, !1), t.lanes = 4194304);
          }
        else {
          if (!a)
            if (l = Zf(n), l !== null) {
              if (t.flags |= 128, a = !0, l = l.updateQueue, t.updateQueue = l, ni(t, l), Zn(u, !0), u.tail === null && u.tailMode !== "collapsed" && u.tailMode !== "visible" && !n.alternate && !al)
                return xl(t), null;
            } else
              2 * Ct() - u.renderingStartTime > hi && e !== 536870912 && (t.flags |= 128, a = !0, Zn(u, !1), t.lanes = 4194304);
          u.isBackwards ? (n.sibling = t.child, t.child = n) : (l = u.last, l !== null ? l.sibling = n : t.child = n, u.last = n);
        }
        if (u.tail !== null) {
          l = u.tail;
          l: {
            for (e = l; e !== null; ) {
              if (e.alternate !== null) {
                e = !1;
                break l;
              }
              e = e.sibling;
            }
            e = !0;
          }
          return u.rendering = l, u.tail = l.sibling, u.renderingStartTime = Ct(), l.sibling = null, n = Ot.current, n = a ? n & 1 | 2 : n & 1, u.tailMode === "visible" || u.tailMode === "collapsed" || !e || al ? Xn(t, n) : (e = n, ll(zt, t), ll(Ot, e), Ht === null && (Ht = t)), al && nu(t, u.treeForkCount), l;
        }
        return xl(t), null;
      case 22:
      case 23:
        return te(t), Dc(), u = t.memoizedState !== null, l !== null ? l.memoizedState !== null !== u && (t.flags |= 8192) : u && (t.flags |= 8192), u ? (e & 536870912) !== 0 && (t.flags & 128) === 0 && (xl(t), t.subtreeFlags & 6 && (t.flags |= 8192)) : xl(t), e = t.updateQueue, e !== null && ni(t, e.retryQueue), e = null, l !== null && l.memoizedState !== null && l.memoizedState.cachePool !== null && (e = l.memoizedState.cachePool.pool), u = null, t.memoizedState !== null && t.memoizedState.cachePool !== null && (u = t.memoizedState.cachePool.pool), u !== e && (t.flags |= 2048), l !== null && Ol(ra), null;
      case 24:
        return e = null, l !== null && (e = l.memoizedState.cache), t.memoizedState.cache !== e && (t.flags |= 2048), iu(ot), xl(t), null;
      case 25:
        return null;
      case 30:
        return t.flags |= 33554432, xl(t), null;
    }
    throw Error(s(156, t.tag));
  }
  function Pd(l, t) {
    switch (dc(t), t.tag) {
      case 1:
        return l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 3:
        return iu(ot), $e(), l = t.flags, (l & 65536) !== 0 && (l & 128) === 0 ? (t.flags = l & -65537 | 128, t) : null;
      case 26:
      case 27:
      case 5:
        return yu(t), null;
      case 31:
        if (t.memoizedState !== null) {
          if (te(t), t.alternate === null)
            throw Error(s(340));
          fa();
        }
        return l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 13:
        if (te(t), l = t.memoizedState, l !== null && l.dehydrated !== null) {
          if (t.alternate === null)
            throw Error(s(340));
          fa();
        }
        return l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 19:
        return Nc(t), l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, l = t.memoizedState, l !== null && (l.rendering = null, l.tail = null), t.flags |= 4, t) : null;
      case 4:
        return $e(), null;
      case 10:
        return iu(t.type), null;
      case 22:
      case 23:
        return te(t), Dc(), l !== null && Ol(ra), l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 24:
        return iu(ot), null;
      case 25:
        return null;
      default:
        return null;
    }
  }
  function pr(l, t) {
    switch (dc(t), t.tag) {
      case 3:
        iu(ot), $e();
        break;
      case 26:
      case 27:
      case 5:
        yu(t);
        break;
      case 4:
        $e();
        break;
      case 31:
        t.memoizedState !== null && te(t);
        break;
      case 13:
        te(t);
        break;
      case 19:
        Nc(t);
        break;
      case 10:
        iu(t.type);
        break;
      case 22:
      case 23:
        te(t), Dc(), l !== null && Ol(ra);
        break;
      case 24:
        iu(ot);
    }
  }
  function Kn(l, t) {
    try {
      var e = t.updateQueue, u = e !== null ? e.lastEffect : null;
      if (u !== null) {
        var a = u.next;
        e = a;
        do {
          if ((e.tag & l) === l) {
            u = void 0;
            var n = e.create, f = e.inst;
            u = n(), f.destroy = u;
          }
          e = e.next;
        } while (e !== a);
      }
    } catch (c) {
      _l(t, t.return, c);
    }
  }
  function Bu(l, t, e) {
    try {
      var u = t.updateQueue, a = u !== null ? u.lastEffect : null;
      if (a !== null) {
        var n = a.next;
        u = n;
        do {
          if ((u.tag & l) === l) {
            var f = u.inst, c = f.destroy;
            if (c !== void 0) {
              f.destroy = void 0, a = t;
              var v = e, S = c;
              try {
                S();
              } catch (A) {
                _l(
                  a,
                  v,
                  A
                );
              }
            }
          }
          u = u.next;
        } while (u !== n);
      }
    } catch (A) {
      _l(t, t.return, A);
    }
  }
  function Br(l) {
    var t = l.updateQueue;
    if (t !== null) {
      var e = l.stateNode;
      try {
        _s(t, e);
      } catch (u) {
        _l(l, l.return, u);
      }
    }
  }
  function xr(l, t, e) {
    e.props = ga(
      l.type,
      l.memoizedProps
    ), e.state = l.memoizedState;
    try {
      e.componentWillUnmount();
    } catch (u) {
      _l(l, t, u);
    }
  }
  function Xe(l, t) {
    try {
      var e = l.ref;
      if (e !== null) {
        switch (l.tag) {
          case 26:
          case 27:
          case 5:
            var u = l.stateNode;
            break;
          case 30:
            var a = l.stateNode, n = eu(l.memoizedProps, a);
            (a.ref === null || a.ref.name !== n) && (a.ref = Qv(n)), u = a.ref;
            break;
          case 7:
            if (l.stateNode === null) {
              var f = new fe(l);
              b(
                l.child,
                !1,
                Vm,
                f,
                void 0,
                void 0
              ), l.stateNode = f;
            }
            u = l.stateNode;
            break;
          default:
            u = l.stateNode;
        }
        typeof e == "function" ? l.refCleanup = e(u) : e.current = u;
      }
    } catch (c) {
      _l(l, t, c);
    }
  }
  function Mt(l, t) {
    var e = l.ref, u = l.refCleanup;
    if (e !== null)
      if (typeof u == "function")
        try {
          u();
        } catch (a) {
          _l(l, t, a);
        } finally {
          l.refCleanup = null, l = l.alternate, l != null && (l.refCleanup = null);
        }
      else if (typeof e == "function")
        try {
          e(null);
        } catch (a) {
          _l(l, t, a);
        }
      else e.current = null;
  }
  function fi(l, t) {
    if ((l.tag === 5 || l.tag === 27 || l.tag === 6) && l.alternate === null && t !== null)
      for (var e = 0; e < t.length; e++)
        wv(
          l.stateNode,
          t[e]
        );
  }
  function Yr(l) {
    for (var t = l.return; t !== null && (f0(t) && wv(l.stateNode, t.stateNode), !n0(t)); )
      t = t.return;
  }
  function Jn(l) {
    for (var t = l.return; t !== null && (f0(t) && Zm(l.stateNode, t.stateNode), !n0(t)); )
      t = t.return;
  }
  function n0(l) {
    return l.tag === 5 || l.tag === 3 || l.tag === 27;
  }
  function f0(l) {
    return l && l.tag === 7 && l.stateNode !== null;
  }
  function i0(l) {
    var t = l.type, e = l.memoizedProps, u = l.stateNode;
    try {
      l: switch (t) {
        case "button":
        case "input":
        case "select":
        case "textarea":
          e.autoFocus && u.focus();
          break l;
        case "img":
          e.src ? u.src = e.src : e.srcSet && (u.srcset = e.srcSet);
      }
    } catch (a) {
      _l(l, l.return, a);
    }
  }
  function c0(l, t, e) {
    try {
      var u = l.stateNode;
      Om(u, l.type, e, t), u[El] = t;
    } catch (a) {
      _l(l, l.return, a);
    }
  }
  function qr(l) {
    return l.tag === 5 || l.tag === 3 || l.tag === 26 || l.tag === 27 && Lu(l.type) || l.tag === 4;
  }
  function o0(l) {
    l: for (; ; ) {
      for (; l.sibling === null; ) {
        if (l.return === null || qr(l.return)) return null;
        l = l.return;
      }
      for (l.sibling.return = l.return, l = l.sibling; l.tag !== 5 && l.tag !== 6 && l.tag !== 18; ) {
        if (l.tag === 27 && Lu(l.type) || l.flags & 2 || l.child === null || l.tag === 4) continue l;
        l.child.return = l, l = l.child;
      }
      if (!(l.flags & 2)) return l.stateNode;
    }
  }
  function s0(l, t, e, u) {
    var a = l.tag;
    if (a === 5 || a === 6)
      a = l.stateNode, t ? (e.nodeType === 9 ? e.body : e.nodeName === "HTML" ? e.ownerDocument.body : e).insertBefore(a, t) : (t = e.nodeType === 9 ? e.body : e.nodeName === "HTML" ? e.ownerDocument.body : e, t.appendChild(a), e = e._reactRootContainer, e != null || t.onclick !== null || (t.onclick = Ye)), fi(l, u), sl = !0;
    else if (a !== 4 && (a === 27 && (fi(l, u), u = null, Lu(l.type) && (e = l.stateNode, t = null)), l = l.child, l !== null))
      for (s0(
        l,
        t,
        e,
        u
      ), l = l.sibling; l !== null; )
        s0(
          l,
          t,
          e,
          u
        ), l = l.sibling;
  }
  function ii(l, t, e, u) {
    var a = l.tag;
    if (a === 5 || a === 6)
      a = l.stateNode, t ? e.insertBefore(a, t) : e.appendChild(a), fi(l, u), sl = !0;
    else if (a !== 4 && (a === 27 && (fi(l, u), u = null, Lu(l.type) && (e = l.stateNode)), l = l.child, l !== null))
      for (ii(
        l,
        t,
        e,
        u
      ), l = l.sibling; l !== null; )
        ii(
          l,
          t,
          e,
          u
        ), l = l.sibling;
  }
  function Gr(l) {
    var t = l.stateNode, e = l.memoizedProps;
    try {
      for (var u = l.type, a = t.attributes; a.length; )
        t.removeAttributeNode(a[0]);
      Dt(t, u, e), t[ml] = l, t[El] = e;
    } catch (n) {
      _l(l, l.return, n);
    }
  }
  var ci = !1, ee = null;
  function Xr(l) {
    (l.tag === 30 || (l.subtreeFlags & 33554432) !== 0) && (ci = !0);
  }
  var je = null;
  function jr() {
    var l = je;
    return je = null, l;
  }
  var Kt = 0;
  function wa(l, t, e, u, a) {
    return Kt = 0, Lr(
      l.child,
      t,
      e,
      u,
      a
    );
  }
  function Lr(l, t, e, u, a) {
    for (var n = !1; l !== null; ) {
      if (l.tag === 5) {
        var f = l.stateNode;
        if (u !== null) {
          var c = F0(f);
          u.push(c), c.view && (n = !0);
        } else
          n || F0(f).view && (n = !0);
        ci = !0, jv(
          f,
          Kt === 0 ? t : t + "_" + Kt,
          e
        ), Kt++;
      } else (l.tag !== 22 || l.memoizedState === null) && (l.tag === 30 && a || Lr(
        l.child,
        t,
        e,
        u,
        a
      ) && (n = !0));
      l = l.sibling;
    }
    return n;
  }
  function Le(l, t) {
    for (; l !== null; )
      l.tag === 5 ? Lv(l.stateNode, l.memoizedProps) : (l.tag !== 22 || l.memoizedState === null) && (l.tag === 30 && t || Le(
        l.child,
        t
      )), l = l.sibling;
  }
  function oi(l) {
    if ((l.subtreeFlags & 18874368) !== 0)
      for (l = l.child; l !== null; ) {
        if ((l.tag !== 22 || l.memoizedState === null) && (oi(l), l.tag === 30 && (l.flags & 18874368) !== 0 && l.stateNode.paired)) {
          var t = l.memoizedProps;
          if (t.name == null || t.name === "auto")
            throw Error(s(544));
          var e = t.name;
          t = uu(t.default, t.share), t !== "none" && (wa(
            l,
            e,
            t,
            null,
            !1
          ) || Le(l.child, !1));
        }
        l = l.sibling;
      }
  }
  function r0(l, t) {
    if (l.tag === 30) {
      var e = l.stateNode, u = l.memoizedProps, a = eu(u, e), n = uu(
        u.default,
        e.paired ? u.share : u.enter
      );
      n !== "none" ? wa(l, a, n, null, !1) ? (oi(l), e.paired || t || en(l, u.onEnter)) : Le(l.child, !1) : oi(l);
    } else if ((l.subtreeFlags & 33554432) !== 0)
      for (l = l.child; l !== null; )
        r0(l, t), l = l.sibling;
    else oi(l);
  }
  function v0(l) {
    if (ee !== null && ee.size !== 0) {
      var t = ee;
      if ((l.subtreeFlags & 18874368) !== 0)
        for (l = l.child; l !== null; ) {
          if (l.tag !== 22 || l.memoizedState === null) {
            if (l.tag === 30 && (l.flags & 18874368) !== 0) {
              var e = l.memoizedProps, u = e.name;
              if (u != null && u !== "auto") {
                var a = t.get(u);
                if (a !== void 0) {
                  var n = uu(
                    e.default,
                    e.share
                  );
                  if (n !== "none" && (wa(
                    l,
                    u,
                    n,
                    null,
                    !1
                  ) ? (n = l.stateNode, a.paired = n, n.paired = a, en(l, e.onShare)) : Le(l.child, !1)), t.delete(u), t.size === 0) break;
                }
              }
            }
            v0(l);
          }
          l = l.sibling;
        }
    }
  }
  function d0(l) {
    if (l.tag === 30) {
      var t = l.memoizedProps, e = eu(t, l.stateNode), u = ee !== null ? ee.get(e) : void 0, a = uu(
        t.default,
        u !== void 0 ? t.share : t.exit
      );
      a !== "none" && (wa(l, e, a, null, !1) ? u !== void 0 ? (a = l.stateNode, u.paired = a, a.paired = u, ee.delete(e), en(l, t.onShare)) : en(l, t.onExit) : Le(l.child, !1)), ee !== null && v0(l);
    } else if ((l.subtreeFlags & 33554432) !== 0)
      for (l = l.child; l !== null; )
        d0(l), l = l.sibling;
    else
      ee !== null && v0(l);
  }
  function Qr(l) {
    for (l = l.child; l !== null; ) {
      if (l.tag === 30) {
        var t = l.memoizedProps, e = eu(t, l.stateNode);
        t = uu(t.default, t.update), l.flags &= -5, t !== "none" && wa(
          l,
          e,
          t,
          l.memoizedState = [],
          !1
        );
      } else
        (l.subtreeFlags & 33554432) !== 0 && Qr(l);
      l = l.sibling;
    }
  }
  function m0(l) {
    if ((l.subtreeFlags & 18874368) !== 0)
      for (l = l.child; l !== null; ) {
        if (l.tag !== 22 || l.memoizedState === null) {
          if (l.tag === 30 && (l.flags & 18874368) !== 0) {
            var t = l.stateNode;
            t.paired !== null && (t.paired = null, Le(l.child, !1));
          }
          m0(l);
        }
        l = l.sibling;
      }
  }
  function si(l) {
    if (l.tag === 30)
      l.stateNode.paired = null, Le(l.child, !1), m0(l);
    else if ((l.subtreeFlags & 33554432) !== 0)
      for (l = l.child; l !== null; )
        si(l), l = l.sibling;
    else m0(l);
  }
  function Vr(l) {
    for (l = l.child; l !== null; )
      l.tag === 30 ? Le(l.child, !1) : (l.subtreeFlags & 33554432) !== 0 && Vr(l), l = l.sibling;
  }
  function y0(l, t, e, u, a, n, f) {
    for (var c = !1; t !== null; ) {
      if (t.tag === 5) {
        var v = t.stateNode;
        if (n !== null && Kt < n.length) {
          var S = n[Kt], A = F0(v);
          (S.view || A.view) && (c = !0);
          var z;
          if (z = (l.flags & 4) === 0)
            if (A.clip) z = !0;
            else {
              z = S.rect;
              var g = A.rect;
              z = z.y !== g.y || z.x !== g.x || z.height !== g.height || z.width !== g.width;
            }
          z && (l.flags |= 4), A.abs ? A = !S.abs : (S = S.rect, A = A.rect, A = S.height !== A.height || S.width !== A.width), A && (l.flags |= 32);
        } else l.flags |= 32;
        (l.flags & 4) !== 0 && jv(
          v,
          Kt === 0 ? e : e + "_" + Kt,
          a
        ), c && (l.flags & 4) !== 0 || (je === null && (je = []), je.push(
          v,
          Kt === 0 ? u : u + "_" + Kt,
          t.memoizedProps
        )), Kt++;
      } else (t.tag !== 22 || t.memoizedState === null) && (t.tag === 30 && f ? l.flags |= t.flags & 32 : y0(
        l,
        t.child,
        e,
        u,
        a,
        n,
        f
      ) && (c = !0));
      t = t.sibling;
    }
    return c;
  }
  function Zr(l, t) {
    for (l = l.child; l !== null; ) {
      if (l.tag === 30) {
        var e = l.memoizedProps, u = l.stateNode, a = eu(e, u), n = uu(e.default, e.update), f;
        f = l.memoizedState, l.memoizedState = null, u = l;
        var c = l.child;
        Kt = 0, a = y0(
          u,
          c,
          a,
          a,
          n,
          f,
          !1
        ), (l.flags & 4) !== 0 && a && en(l, e.onUpdate);
      } else
        (l.subtreeFlags & 33554432) !== 0 && Zr(l);
      l = l.sibling;
    }
  }
  var Et = !1, Al = !1, Qe = !1, g0 = !1, Kr = typeof WeakSet == "function" ? WeakSet : Set, Tt = null, Ve = !1, Fn = !1, ri = !1, h0 = !1;
  function lm(l, t, e) {
    if (l = l.containerInfo, Q0 = dn, l = Wo(l), uc(l)) {
      if ("selectionStart" in l)
        var u = {
          start: l.selectionStart,
          end: l.selectionEnd
        };
      else
        l: {
          u = (u = l.ownerDocument) && u.defaultView || window;
          var a = u.getSelection && u.getSelection();
          if (a && a.rangeCount !== 0) {
            u = a.anchorNode;
            var n = a.anchorOffset, f = a.focusNode;
            a = a.focusOffset;
            try {
              u.nodeType, f.nodeType;
            } catch {
              u = null;
              break l;
            }
            var c = 0, v = -1, S = -1, A = 0, z = 0, g = l, T = null;
            t: for (; ; ) {
              for (var R; g !== u || n !== 0 && g.nodeType !== 3 || (v = c + n), g !== f || a !== 0 && g.nodeType !== 3 || (S = c + a), g.nodeType === 3 && (c += g.nodeValue.length), (R = g.firstChild) !== null; )
                T = g, g = R;
              for (; ; ) {
                if (g === l) break t;
                if (T === u && ++A === n && (v = c), T === f && ++z === a && (S = c), (R = g.nextSibling) !== null) break;
                g = T, T = g.parentNode;
              }
              g = R;
            }
            u = v === -1 || S === -1 ? null : { start: v, end: S };
          } else u = null;
        }
      u = u || { start: 0, end: 0 };
    } else u = null;
    for (V0 = { focusedElem: l, selectionRange: u }, dn = !1, e = (e & 335544064) === e, Tt = t, t = e ? 9270 : 1024; Tt !== null; ) {
      if (l = Tt, e && (u = l.deletions, u !== null))
        for (n = 0; n < u.length; n++)
          e && d0(u[n]);
      if (l.alternate === null && (l.flags & 2) !== 0)
        e && Xr(l), vi(e);
      else {
        if (l.tag === 22) {
          if (u = l.alternate, l.memoizedState !== null) {
            u !== null && u.memoizedState === null && e && d0(u), vi(e);
            continue;
          } else if (u !== null && u.memoizedState !== null) {
            e && Xr(l), vi(e);
            continue;
          }
        }
        u = l.child, (l.subtreeFlags & t) !== 0 && u !== null ? (u.return = l, Tt = u) : (e && Qr(l), vi(e));
      }
    }
    ee = null;
  }
  function vi(l) {
    for (; Tt !== null; ) {
      var t = Tt, e = l, u = t.alternate, a = t.flags;
      switch (t.tag) {
        case 0:
        case 11:
        case 15:
          break;
        case 1:
          if ((a & 1024) !== 0 && u !== null) {
            e = void 0, a = u.memoizedProps, u = u.memoizedState;
            var n = t.stateNode;
            try {
              var f = ga(
                t.type,
                a
              );
              e = n.getSnapshotBeforeUpdate(
                f,
                u
              ), n.__reactInternalSnapshotBeforeUpdate = e;
            } catch (c) {
              _l(t, t.return, c);
            }
          }
          break;
        case 3:
          if ((a & 1024) !== 0) {
            if (u = t.stateNode.containerInfo, e = u.nodeType, e === 9)
              $0(u);
            else if (e === 1)
              switch (u.nodeName) {
                case "HEAD":
                case "HTML":
                case "BODY":
                  $0(u);
                  break;
                default:
                  u.textContent = "";
              }
          }
          break;
        case 5:
        case 26:
        case 27:
        case 6:
        case 4:
        case 17:
          break;
        case 30:
          e && u !== null && (e = eu(
            u.memoizedProps,
            u.stateNode
          ), a = t.memoizedProps, a = uu(a.default, a.update), a !== "none" && wa(
            u,
            e,
            a,
            u.memoizedState = [],
            !0
          ));
          break;
        default:
          if ((a & 1024) !== 0) throw Error(s(163));
      }
      if (u = t.sibling, u !== null) {
        u.return = t.return, Tt = u;
        break;
      }
      Tt = t.return;
    }
  }
  function Jr(l, t, e) {
    var u = e.flags;
    switch (e.tag) {
      case 0:
      case 11:
      case 15:
        Ze(l, e), u & 4 && Kn(5, e);
        break;
      case 1:
        if (Ze(l, e), u & 4)
          if (l = e.stateNode, t === null)
            try {
              l.componentDidMount();
            } catch (f) {
              _l(e, e.return, f);
            }
          else {
            var a = ga(
              e.type,
              t.memoizedProps
            );
            t = t.memoizedState;
            try {
              l.componentDidUpdate(
                a,
                t,
                l.__reactInternalSnapshotBeforeUpdate
              );
            } catch (f) {
              _l(
                e,
                e.return,
                f
              );
            }
          }
        u & 64 && Br(e), u & 512 && Xe(e, e.return);
        break;
      case 3:
        if (Ze(l, e), u & 64 && (l = e.updateQueue, l !== null)) {
          if (t = null, e.child !== null)
            switch (e.child.tag) {
              case 27:
              case 5:
                t = e.child.stateNode;
                break;
              case 1:
                t = e.child.stateNode;
            }
          try {
            _s(l, t);
          } catch (f) {
            _l(e, e.return, f);
          }
        }
        break;
      case 27:
        t === null && u & 4 && Gr(e);
      case 26:
      case 5:
        Ze(l, e), t === null && u & 4 && i0(e), u & 512 && Xe(e, e.return);
        break;
      case 12:
        Ze(l, e);
        break;
      case 31:
        Ze(l, e), u & 4 && $r(l, e);
        break;
      case 13:
        Ze(l, e), u & 4 && Ir(l, e), u & 64 && (l = e.memoizedState, l !== null && (l = l.dehydrated, l !== null && (e = vm.bind(
          null,
          e
        ), Fm(l, e))));
        break;
      case 22:
        if (u = e.memoizedState !== null || Et, !u) {
          var n = t !== null && t.memoizedState !== null || Al;
          t = Et, a = Al, Et = u, (Al = n) && !a ? (u = 2, (e.subtreeFlags & 8772) !== 0 && (u |= 1), De(
            l,
            e,
            u
          )) : Ze(l, e), Et = t, Al = a;
        }
        break;
      case 30:
        Ze(l, e), u & 512 && Xe(e, e.return);
        break;
      case 7:
        u & 512 && Xe(e, e.return);
      default:
        Ze(l, e);
    }
  }
  function S0(l, t) {
    for (l = l.child; l !== null; )
      Fr(l, t), l = l.sibling;
  }
  function Fr(l, t) {
    switch (l.tag) {
      case 5:
      case 26:
        try {
          var e = l.stateNode;
          if (t) {
            var u = e.style;
            typeof u.setProperty == "function" ? u.setProperty("display", "none", "important") : u.display = "none";
          } else {
            var a = l.stateNode, n = l.memoizedProps.style, f = n != null && n.hasOwnProperty("display") ? n.display : null;
            a.style.display = f == null || typeof f == "boolean" ? "" : ("" + f).trim();
          }
        } catch (v) {
          _l(l, l.return, v);
        }
        E0(l, t);
        break;
      case 6:
        try {
          l.stateNode.nodeValue = t ? "" : l.memoizedProps, sl = !0;
        } catch (v) {
          _l(l, l.return, v);
        }
        break;
      case 18:
        try {
          var c = l.stateNode;
          t ? Xv(c, !0) : Xv(l.stateNode, !1);
        } catch (v) {
          _l(l, l.return, v);
        }
        break;
      case 22:
      case 23:
        l.memoizedState === null && S0(l, t);
        break;
      default:
        S0(l, t);
    }
  }
  function E0(l, t) {
    if (l.subtreeFlags & 67108864)
      for (l = l.child; l !== null; ) {
        l: {
          var e = l, u = t;
          switch (e.tag) {
            case 4:
              Fr(e, u);
              break l;
            case 22:
              e.memoizedState === null && E0(e, u);
              break l;
            default:
              E0(e, u);
          }
        }
        l = l.sibling;
      }
  }
  function wr(l) {
    var t = l.alternate;
    t !== null && (l.alternate = null, wr(t)), l.child = null, l.deletions = null, l.sibling = null, l.tag === 5 && (t = l.stateNode, t !== null && _e(t)), l.stateNode = null, l.return = null, l.dependencies = null, l.memoizedProps = null, l.memoizedState = null, l.pendingProps = null, l.stateNode = null, l.updateQueue = null;
  }
  var Xl = null, Jt = !1;
  function Oe(l, t, e) {
    for (e = e.child; e !== null; )
      Wr(l, t, e), e = e.sibling;
  }
  function Wr(l, t, e) {
    if (X && typeof X.onCommitFiberUnmount == "function")
      try {
        X.onCommitFiberUnmount(x, e);
      } catch {
      }
    switch (e.tag) {
      case 26:
        Al || Mt(e, t), Oe(
          l,
          t,
          e
        ), e.memoizedState ? e.memoizedState.count-- : e.stateNode && !Al && (e = e.stateNode, e.parentNode.removeChild(e));
        break;
      case 27:
        Al || Mt(e, t), Jn(e);
        var u = Xl, a = Jt;
        Lu(e.type) && (Xl = e.stateNode, Jt = !1), Oe(
          l,
          t,
          e
        ), Pv(
          e.stateNode,
          e.type,
          e.memoizedProps
        ), Xl = u, Jt = a;
        break;
      case 5:
        Al || Mt(e, t), Jn(e);
      case 6:
        if (e.tag === 6 && Jn(e), u = Xl, a = Jt, Xl = null, Oe(
          l,
          t,
          e
        ), Xl = u, Jt = a, Xl !== null)
          if (Jt)
            try {
              (Xl.nodeType === 9 ? Xl.body : Xl.nodeName === "HTML" ? Xl.ownerDocument.body : Xl).removeChild(e.stateNode), sl = !0;
            } catch (n) {
              _l(
                e,
                t,
                n
              );
            }
          else
            try {
              Xl.removeChild(e.stateNode), sl = !0;
            } catch (n) {
              _l(
                e,
                t,
                n
              );
            }
        break;
      case 18:
        Xl !== null && (Jt ? (l = Xl, Gv(
          l.nodeType === 9 ? l.body : l.nodeName === "HTML" ? l.ownerDocument.body : l,
          e.stateNode
        ), mn(l)) : Gv(Xl, e.stateNode));
        break;
      case 4:
        u = Xl, a = Jt, Xl = e.stateNode.containerInfo, Jt = !0, Oe(
          l,
          t,
          e
        ), Xl = u, Jt = a;
        break;
      case 0:
      case 11:
      case 14:
      case 15:
        Bu(2, e, t), Al || Bu(4, e, t), Oe(
          l,
          t,
          e
        );
        break;
      case 1:
        Al || (Mt(e, t), u = e.stateNode, typeof u.componentWillUnmount == "function" && xr(
          e,
          t,
          u
        )), Oe(
          l,
          t,
          e
        );
        break;
      case 21:
        Oe(
          l,
          t,
          e
        );
        break;
      case 22:
        Al = (u = Al) || e.memoizedState !== null, Oe(
          l,
          t,
          e
        ), Al = u;
        break;
      case 30:
        Mt(e, t), Oe(
          l,
          t,
          e
        );
        break;
      case 7:
        Al || Mt(e, t), Oe(
          l,
          t,
          e
        );
        break;
      default:
        Oe(
          l,
          t,
          e
        );
    }
  }
  function $r(l, t) {
    if (t.memoizedState === null && (l = t.alternate, l !== null && (l = l.memoizedState, l !== null))) {
      l = l.dehydrated;
      try {
        mn(l);
      } catch (e) {
        _l(t, t.return, e);
      }
    }
  }
  function Ir(l, t) {
    if (t.memoizedState === null && (l = t.alternate, l !== null && (l = l.memoizedState, l !== null && (l = l.dehydrated, l !== null))))
      try {
        mn(l);
      } catch (e) {
        _l(t, t.return, e);
      }
  }
  function tm(l) {
    switch (l.tag) {
      case 31:
      case 13:
      case 19:
        var t = l.stateNode;
        return t === null && (t = l.stateNode = new Kr()), t;
      case 22:
        return l = l.stateNode, t = l._retryCache, t === null && (t = l._retryCache = new Kr()), t;
      default:
        throw Error(s(435, l.tag));
    }
  }
  function di(l, t) {
    var e = tm(l);
    t.forEach(function(u) {
      if (!e.has(u)) {
        e.add(u);
        var a = dm.bind(null, l, u);
        u.then(a, a);
      }
    });
  }
  function Gt(l, t, e) {
    var u = t.deletions;
    if (u !== null)
      for (var a = 0; a < u.length; a++) {
        var n = u[a], f = l, c = t, v = c;
        l: for (; v !== null; ) {
          switch (v.tag) {
            case 27:
              if (Lu(v.type)) {
                Xl = v.stateNode, Jt = !1;
                break l;
              }
              break;
            case 5:
              Xl = v.stateNode, Jt = !1;
              break l;
            case 3:
            case 4:
              Xl = v.stateNode.containerInfo, Jt = !0;
              break l;
          }
          v = v.return;
        }
        if (Xl === null) throw Error(s(160));
        Wr(f, c, n), Xl = null, Jt = !1, f = n.alternate, f !== null && (f.return = null), n.return = null;
      }
    if (t.subtreeFlags & 13886)
      for (t = t.child; t !== null; )
        kr(t, l, e), t = t.sibling;
  }
  var Me = null;
  function kr(l, t, e) {
    var u = l.alternate, a = l.flags;
    switch (l.tag) {
      case 0:
      case 11:
      case 14:
      case 15:
        if (a & 4 && (u = l.updateQueue, u = u !== null ? u.events : null, u !== null))
          for (var n = 0; n < u.length; n++) {
            var f = u[n];
            f.ref.impl = f.nextImpl;
          }
        Gt(t, l, e), Xt(l), a & 4 && (Bu(3, l, l.return), Kn(3, l), Bu(5, l, l.return));
        break;
      case 1:
        Gt(t, l, e), Xt(l), a & 512 && (Al || u === null || Mt(u, u.return)), a & 64 && Et && (l = l.updateQueue, l !== null && (t = l.callbacks, t !== null && (e = l.shared.hiddenCallbacks, l.shared.hiddenCallbacks = e === null ? t : e.concat(t))));
        break;
      case 26:
        if (n = Me, Gt(t, l, e), Xt(l), a & 512 && (Al || u === null || Mt(u, u.return)), a & 4)
          if (a = u !== null ? u.memoizedState : null, e = l.memoizedState, u === null)
            if (e === null)
              if (l.stateNode === null)
                if (Et)
                  l.stateNode = xv(
                    l.type,
                    l.memoizedProps,
                    t.containerInfo,
                    l
                  );
                else {
                  l: {
                    t = l.type, e = l.memoizedProps, a = n.ownerDocument || n;
                    t: switch (t) {
                      case "title":
                        u = a.getElementsByTagName("title")[0], (!u || u[xe] || u[ml] || u.namespaceURI === "http://www.w3.org/2000/svg" || u.hasAttribute("itemprop")) && (u = a.createElement(t), a.head.insertBefore(
                          u,
                          a.querySelector("head > title")
                        )), Dt(u, t, e), u[ml] = l, ct(u), t = u;
                        break l;
                      case "link":
                        if (n = n1(
                          "link",
                          "href",
                          a
                        ).get(t + (e.href || ""))) {
                          for (f = 0; f < n.length; f++)
                            if (u = n[f], u.getAttribute("href") === (e.href == null || e.href === "" ? null : e.href) && u.getAttribute("rel") === (e.rel == null ? null : e.rel) && u.getAttribute("title") === (e.title == null ? null : e.title) && u.getAttribute("crossorigin") === (e.crossOrigin == null ? null : e.crossOrigin)) {
                              n.splice(f, 1);
                              break t;
                            }
                        }
                        u = a.createElement(t), Dt(u, t, e), a.head.appendChild(u);
                        break;
                      case "meta":
                        if (n = n1(
                          "meta",
                          "content",
                          a
                        ).get(t + (e.content || ""))) {
                          for (f = 0; f < n.length; f++)
                            if (u = n[f], u.getAttribute("content") === (e.content == null ? null : "" + e.content) && u.getAttribute("name") === (e.name == null ? null : e.name) && u.getAttribute("property") === (e.property == null ? null : e.property) && u.getAttribute("http-equiv") === (e.httpEquiv == null ? null : e.httpEquiv) && u.getAttribute("charset") === (e.charSet == null ? null : e.charSet)) {
                              n.splice(f, 1);
                              break t;
                            }
                        }
                        u = a.createElement(t), Dt(u, t, e), a.head.appendChild(u);
                        break;
                      default:
                        throw Error(s(468, t));
                    }
                    u[ml] = l, ct(u), t = u;
                  }
                  l.stateNode = t;
                }
              else
                Et || uo(n, l.type, l.stateNode);
            else
              l.stateNode = a1(
                n,
                e,
                l.memoizedProps
              );
          else
            a !== e ? (a === null ? (t = u.stateNode, t === null || Al || t.parentNode.removeChild(t)) : a.count--, e === null ? Et || uo(n, l.type, l.stateNode) : a1(n, e, l.memoizedProps)) : e === null && l.stateNode !== null && c0(
              l,
              l.memoizedProps,
              u.memoizedProps
            );
        break;
      case 27:
        Gt(t, l, e), Xt(l), a & 512 && (Al || u === null || Mt(u, u.return)), u !== null && a & 4 && c0(
          l,
          l.memoizedProps,
          u.memoizedProps
        );
        break;
      case 5:
        if (n = Qe, Qe = !1, Gt(t, l, e), Qe = n, Xt(l), a & 512 && (Al || u === null || Mt(u, u.return)), l.flags & 32) {
          t = l.stateNode;
          try {
            Ca(t, ""), sl = !0;
          } catch (A) {
            _l(l, l.return, A);
          }
        }
        a & 4 && l.stateNode != null && (t = l.memoizedProps, c0(
          l,
          t,
          u !== null ? u.memoizedProps : t
        )), a & 1024 && (g0 = !0);
        break;
      case 6:
        if (Gt(t, l, e), Xt(l), a & 4) {
          if (l.stateNode === null)
            throw Error(s(162));
          t = l.memoizedProps, e = l.stateNode;
          try {
            e.nodeValue = t, sl = !0;
          } catch (A) {
            _l(l, l.return, A);
          }
        }
        break;
      case 3:
        if (sl = !1, Ri = null, n = Me, Me = ef(t.containerInfo), Gt(t, l, e), Me = n, Xt(l), a & 4 && u !== null && u.memoizedState.isDehydrated)
          try {
            mn(t.containerInfo);
          } catch (A) {
            _l(l, l.return, A);
          }
        g0 && (g0 = !1, Pr(l)), sl = !1;
        break;
      case 4:
        a = Qe, Qe = Et, u = bt(), n = Me, Me = ef(
          l.stateNode.containerInfo
        ), Gt(t, l, e), Xt(l), Me = n, sl && Fn && (ri = !0), sl = u, Qe = a;
        break;
      case 12:
        Gt(t, l, e), Xt(l);
        break;
      case 31:
        Gt(t, l, e), Xt(l), a & 4 && (t = l.updateQueue, t !== null && (l.updateQueue = null, di(l, t)));
        break;
      case 13:
        Gt(t, l, e), Xt(l), l.child.flags & 8192 && l.memoizedState !== null != (u !== null && u.memoizedState !== null) && (gi = Ct()), a & 4 && (t = l.updateQueue, t !== null && (l.updateQueue = null, di(l, t)));
        break;
      case 22:
        n = l.memoizedState !== null, f = u !== null && u.memoizedState !== null;
        var c = Et, v = Al, S = Qe;
        Et = c || n, Qe = S || n, Al = v || f, Gt(t, l, e), Al = v, Qe = S, Et = c, Xt(l), a & 8192 && (t = l.stateNode, t._visibility = n ? t._visibility & -2 : t._visibility | 1, !n || u === null || f || Et || Al || (t = f || Al, e = Et, u = Al, Et = n || Et, Al = t, xu(l, 2), Et = e, Al = u), !n && Qe || S0(l, n)), a & 4 && (t = l.updateQueue, t !== null && (e = t.retryQueue, e !== null && (t.retryQueue = null, di(l, e))));
        break;
      case 19:
        Gt(t, l, e), Xt(l), a & 4 && (t = l.updateQueue, t !== null && (l.updateQueue = null, di(l, t)));
        break;
      case 30:
        a & 512 && (Al || u === null || Mt(u, u.return)), a = bt(), n = Fn, f = (e & 335544064) === e, c = l.memoizedProps, Fn = f && uu(
          c.default,
          c.update
        ) !== "none", Gt(t, l, e), Xt(l), f && u !== null && sl && (l.flags |= 4), Fn = n, sl = a;
        break;
      case 21:
        break;
      case 7:
        a & 512 && (Al || u === null || Mt(u, u.return)), u && u.stateNode !== null && (u.stateNode._fragmentFiber = l);
      default:
        Gt(t, l, e), Xt(l);
    }
  }
  function Xt(l) {
    var t = l.flags;
    if (t & 2) {
      try {
        for (var e, u = l.return; u !== null; ) {
          if (qr(u)) {
            e = u;
            break;
          }
          u = u.return;
        }
        u = null;
        for (var a = l.return; a !== null; ) {
          if (f0(a)) {
            var n = a.stateNode;
            u === null ? u = [n] : u.push(n);
          }
          if (n0(a)) break;
          a = a.return;
        }
        var f = u;
        if (e == null) throw Error(s(160));
        switch (e.tag) {
          case 27:
            var c = e.stateNode, v = o0(l);
            ii(
              l,
              v,
              c,
              f
            );
            break;
          case 5:
            var S = e.stateNode;
            e.flags & 32 && (Ca(S, ""), e.flags &= -33);
            var A = o0(l);
            ii(
              l,
              A,
              S,
              f
            );
            break;
          case 3:
          case 4:
            var z = e.stateNode.containerInfo, g = o0(l);
            s0(
              l,
              g,
              z,
              f
            );
            break;
          default:
            throw Error(s(161));
        }
      } catch (T) {
        _l(l, l.return, T);
      }
      l.flags &= -3;
    }
    t & 4096 && (l.flags &= -4097);
  }
  function Pr(l) {
    if (l.subtreeFlags & 1024)
      for (l = l.child; l !== null; ) {
        var t = l;
        Pr(t), t.tag === 5 && t.flags & 1024 && (t = t.stateNode, dn = !0, t.reset(), dn = !1), l = l.sibling;
      }
  }
  function Wa(l, t) {
    if (t.subtreeFlags & 9270)
      for (t = t.child; t !== null; )
        lv(t, l), t = t.sibling;
    else Zr(t);
  }
  function lv(l, t) {
    var e = l.alternate;
    if (e === null) r0(l, !1);
    else
      switch (l.tag) {
        case 3:
          if (h0 = Ve = !1, jr(), Wa(t, l), !Ve && !ri) {
            if (l = je, l !== null)
              for (var u = 0; u < l.length; u += 3) {
                e = l[u];
                var a = l[u + 1];
                Lv(e, l[u + 2]), e = e.ownerDocument.documentElement, e !== null && e.animate(
                  { opacity: [0, 0], pointerEvents: ["none", "none"] },
                  {
                    duration: 0,
                    fill: "forwards",
                    pseudoElement: "::view-transition-group(" + a + ")"
                  }
                );
              }
            l = t.containerInfo, l = l.nodeType === 9 ? l.documentElement : l.ownerDocument.documentElement, l !== null && l.style.viewTransitionName === "" && (l.style.viewTransitionName = "none", l.animate(
              { opacity: [0, 0], pointerEvents: ["none", "none"] },
              {
                duration: 0,
                fill: "forwards",
                pseudoElement: "::view-transition-group(root)"
              }
            ), l.animate(
              { width: [0, 0], height: [0, 0] },
              {
                duration: 0,
                fill: "forwards",
                pseudoElement: "::view-transition"
              }
            )), h0 = !0;
          }
          je = null;
          break;
        case 5:
          Wa(t, l);
          break;
        case 4:
          u = Ve, Ve = !1, Wa(t, l), Ve && (ri = !0), Ve = u;
          break;
        case 22:
          l.memoizedState === null && (e.memoizedState !== null ? r0(l, !1) : Wa(t, l));
          break;
        case 30:
          u = Ve, a = jr(), Ve = !1, Wa(t, l), Ve && (l.flags |= 4);
          var n = l.memoizedProps, f = l.stateNode;
          t = eu(n, f), f = eu(e.memoizedProps, f);
          var c = uu(n.default, n.update);
          c === "none" ? t = !1 : (n = e.memoizedState, e.memoizedState = null, e = l.child, Kt = 0, t = y0(
            l,
            e,
            t,
            f,
            c,
            n,
            !0
          ), Kt !== (n === null ? 0 : n.length) && (l.flags |= 32)), (l.flags & 4) !== 0 && t ? (en(
            l,
            l.memoizedProps.onUpdate
          ), je = a) : a !== null && (a.push.apply(a, je), je = a), Ve = (l.flags & 32) !== 0 ? !0 : u;
          break;
        default:
          Wa(t, l);
      }
  }
  function Ze(l, t) {
    if (t.subtreeFlags & 8772)
      for (t = t.child; t !== null; )
        Jr(l, t.alternate, t), t = t.sibling;
  }
  function xu(l, t) {
    for (l = l.child; l !== null; ) {
      var e = l, u = t;
      switch (e.tag) {
        case 0:
        case 11:
        case 14:
        case 15:
          Bu(4, e, e.return), xu(
            e,
            u
          );
          break;
        case 1:
          Mt(e, e.return);
          var a = e.stateNode;
          typeof a.componentWillUnmount == "function" && xr(
            e,
            e.return,
            a
          ), xu(
            e,
            u
          );
          break;
        case 27:
          (u & 2) !== 0 && Pv(
            e.stateNode,
            e.type,
            e.memoizedProps
          );
        case 5:
          Mt(e, e.return), e.tag !== 5 && e.tag !== 27 || Jn(e), xu(
            e,
            u
          );
          break;
        case 6:
          Jn(e);
          break;
        case 26:
          Mt(e, e.return), a = e.stateNode, e.memoizedState !== null || a === null || Al || a.parentNode.removeChild(a), xu(
            e,
            u
          );
          break;
        case 22:
          e.memoizedState === null && xu(
            e,
            u
          );
          break;
        case 30:
          Mt(e, e.return), xu(
            e,
            u
          );
          break;
        case 7:
          Mt(e, e.return);
        default:
          xu(
            e,
            u
          );
      }
      l = l.sibling;
    }
  }
  function De(l, t, e) {
    for (e = (t.subtreeFlags & 8772) !== 0 ? e : e & -2, t = t.child; t !== null; ) {
      var u = t.alternate, a = l, n = t, f = n.flags, c = (e & 1) !== 0;
      switch (n.tag) {
        case 0:
        case 11:
        case 15:
          De(
            a,
            n,
            e
          ), Kn(4, n);
          break;
        case 1:
          if (De(
            a,
            n,
            e
          ), u = n, a = u.stateNode, typeof a.componentDidMount == "function")
            try {
              a.componentDidMount();
            } catch (A) {
              _l(u, u.return, A);
            }
          if (u = n, a = u.updateQueue, a !== null) {
            var v = u.stateNode;
            try {
              var S = a.shared.hiddenCallbacks;
              if (S !== null)
                for (a.shared.hiddenCallbacks = null, a = 0; a < S.length; a++)
                  bs(S[a], v);
            } catch (A) {
              _l(u, u.return, A);
            }
          }
          c && f & 64 && Br(n), Xe(n, n.return);
          break;
        case 27:
          (e & 2) !== 0 && Gr(n);
        case 5:
          n.tag !== 5 && n.tag !== 27 || Yr(n), De(
            a,
            n,
            e
          ), c && u === null && f & 4 && i0(n), Xe(n, n.return);
          break;
        case 6:
          Yr(n);
          break;
        case 26:
          v = n.stateNode, n.memoizedState !== null || v === null || Et || uo(
            ef(v.ownerDocument),
            n.type,
            v
          ), De(
            a,
            n,
            e
          ), c && u === null && f & 4 && i0(n), Xe(n, n.return);
          break;
        case 12:
          De(
            a,
            n,
            e
          );
          break;
        case 31:
          De(
            a,
            n,
            e
          ), c && f & 4 && $r(a, n);
          break;
        case 13:
          De(
            a,
            n,
            e
          ), c && f & 4 && Ir(a, n);
          break;
        case 22:
          n.memoizedState === null && De(
            a,
            n,
            e
          ), Xe(n, n.return);
          break;
        case 30:
          De(
            a,
            n,
            e
          ), Xe(n, n.return);
          break;
        case 7:
          Xe(n, n.return);
        default:
          De(
            a,
            n,
            e
          );
      }
      t = t.sibling;
    }
  }
  function T0(l, t) {
    var e = null;
    l !== null && l.memoizedState !== null && l.memoizedState.cachePool !== null && (e = l.memoizedState.cachePool.pool), l = null, t.memoizedState !== null && t.memoizedState.cachePool !== null && (l = t.memoizedState.cachePool.pool), l !== e && (l != null && l.refCount++, e != null && Hn(e));
  }
  function A0(l, t) {
    l = null, t.alternate !== null && (l = t.alternate.memoizedState.cache), t = t.memoizedState.cache, t !== l && (t.refCount++, l != null && Hn(l));
  }
  function ge(l, t, e, u) {
    var a = (e & 335544064) === e;
    if (t.subtreeFlags & (a ? 10262 : 10256))
      for (t = t.child; t !== null; )
        tv(
          l,
          t,
          e,
          u
        ), t = t.sibling;
    else a && Vr(t);
  }
  function tv(l, t, e, u) {
    var a = (e & 335544064) === e;
    a && t.alternate === null && t.return !== null && t.return.alternate !== null && si(t);
    var n = t.flags;
    switch (t.tag) {
      case 0:
      case 11:
      case 15:
        ge(
          l,
          t,
          e,
          u
        ), n & 2048 && Kn(9, t);
        break;
      case 1:
        ge(
          l,
          t,
          e,
          u
        );
        break;
      case 3:
        ge(
          l,
          t,
          e,
          u
        ), a && h0 && (l = l.containerInfo, l = l.nodeType === 9 ? l.body : l.nodeName === "HTML" ? l.ownerDocument.body : l, l.style.viewTransitionName === "root" && (l.style.viewTransitionName = ""), l = l.ownerDocument.documentElement, l !== null && l.style.viewTransitionName === "none" && (l.style.viewTransitionName = "")), n & 2048 && (n = null, t.alternate !== null && (n = t.alternate.memoizedState.cache), t = t.memoizedState.cache, t !== n && (t.refCount++, n != null && Hn(n)));
        break;
      case 12:
        if (n & 2048) {
          ge(
            l,
            t,
            e,
            u
          ), n = t.stateNode;
          try {
            var f = t.memoizedProps, c = f.id, v = f.onPostCommit;
            typeof v == "function" && v(
              c,
              t.alternate === null ? "mount" : "update",
              n.passiveEffectDuration,
              -0
            );
          } catch (S) {
            _l(t, t.return, S);
          }
        } else
          ge(
            l,
            t,
            e,
            u
          );
        break;
      case 31:
        ge(
          l,
          t,
          e,
          u
        );
        break;
      case 13:
        ge(
          l,
          t,
          e,
          u
        );
        break;
      case 23:
        break;
      case 22:
        f = t.stateNode, c = t.alternate, t.memoizedState !== null ? (a && c !== null && c.memoizedState === null && si(c), f._visibility & 2 ? ge(
          l,
          t,
          e,
          u
        ) : wn(
          l,
          t
        )) : (a && c !== null && c.memoizedState !== null && si(t), f._visibility & 2 ? ge(
          l,
          t,
          e,
          u
        ) : (f._visibility |= 2, $a(
          l,
          t,
          e,
          u,
          (t.subtreeFlags & 10256) !== 0 || !1
        ))), n & 2048 && T0(c, t);
        break;
      case 24:
        ge(
          l,
          t,
          e,
          u
        ), n & 2048 && A0(t.alternate, t);
        break;
      case 30:
        a && (n = t.alternate, n !== null && (Le(n.child, !0), Le(t.child, !0))), ge(
          l,
          t,
          e,
          u
        );
        break;
      default:
        ge(
          l,
          t,
          e,
          u
        );
    }
  }
  function $a(l, t, e, u, a) {
    for (a = a && ((t.subtreeFlags & 10256) !== 0 || !1), t = t.child; t !== null; ) {
      var n = l, f = t, c = e, v = u, S = f.flags;
      switch (f.tag) {
        case 0:
        case 11:
        case 15:
          $a(
            n,
            f,
            c,
            v,
            a
          ), Kn(8, f);
          break;
        case 23:
          break;
        case 22:
          var A = f.stateNode;
          f.memoizedState !== null ? A._visibility & 2 ? $a(
            n,
            f,
            c,
            v,
            a
          ) : wn(
            n,
            f
          ) : (A._visibility |= 2, $a(
            n,
            f,
            c,
            v,
            a
          )), a && S & 2048 && T0(
            f.alternate,
            f
          );
          break;
        case 24:
          $a(
            n,
            f,
            c,
            v,
            a
          ), a && S & 2048 && A0(f.alternate, f);
          break;
        default:
          $a(
            n,
            f,
            c,
            v,
            a
          );
      }
      t = t.sibling;
    }
  }
  function wn(l, t) {
    if (t.subtreeFlags & 10256)
      for (t = t.child; t !== null; ) {
        var e = l, u = t, a = u.flags;
        switch (u.tag) {
          case 22:
            wn(e, u), a & 2048 && T0(
              u.alternate,
              u
            );
            break;
          case 24:
            wn(e, u), a & 2048 && A0(u.alternate, u);
            break;
          default:
            wn(e, u);
        }
        t = t.sibling;
      }
  }
  var ha = 8192;
  function Sa(l, t, e) {
    if (l.subtreeFlags & ha)
      for (l = l.child; l !== null; )
        ev(
          l,
          t,
          e
        ), l = l.sibling;
  }
  function ev(l, t, e) {
    switch (l.tag) {
      case 26:
        Sa(
          l,
          t,
          e
        ), l.flags & ha && (l.memoizedState !== null ? iy(
          e,
          Me,
          l.memoizedState,
          l.memoizedProps
        ) : (l = l.stateNode, (t & 335544128) === t && o1(e, l)));
        break;
      case 5:
        Sa(
          l,
          t,
          e
        ), l.flags & ha && (l = l.stateNode, (t & 335544128) === t && o1(e, l));
        break;
      case 3:
      case 4:
        var u = Me;
        Me = ef(l.stateNode.containerInfo), Sa(
          l,
          t,
          e
        ), Me = u;
        break;
      case 22:
        l.memoizedState === null && (u = l.alternate, u !== null && u.memoizedState !== null ? (u = ha, ha = 16777216, Sa(
          l,
          t,
          e
        ), ha = u) : Sa(
          l,
          t,
          e
        ));
        break;
      case 30:
        if ((l.flags & ha) !== 0 && (u = l.memoizedProps.name, u != null && u !== "auto")) {
          var a = l.stateNode;
          a.paired = null, ee === null && (ee = /* @__PURE__ */ new Map()), ee.set(u, a);
        }
        Sa(
          l,
          t,
          e
        );
        break;
      default:
        Sa(
          l,
          t,
          e
        );
    }
  }
  function uv(l) {
    var t = l.alternate;
    if (t !== null && (l = t.child, l !== null)) {
      t.child = null;
      do
        t = l.sibling, l.sibling = null, l = t;
      while (l !== null);
    }
  }
  function Wn(l) {
    var t = l.deletions;
    if ((l.flags & 16) !== 0) {
      if (t !== null)
        for (var e = 0; e < t.length; e++) {
          var u = t[e];
          Tt = u, nv(
            u,
            l
          );
        }
      uv(l);
    }
    if (l.subtreeFlags & 10256)
      for (l = l.child; l !== null; )
        av(l), l = l.sibling;
  }
  function av(l) {
    switch (l.tag) {
      case 0:
      case 11:
      case 15:
        Wn(l), l.flags & 2048 && Bu(9, l, l.return);
        break;
      case 3:
        Wn(l);
        break;
      case 12:
        Wn(l);
        break;
      case 22:
        var t = l.stateNode;
        l.memoizedState !== null && t._visibility & 2 && (l.return === null || l.return.tag !== 13) ? (t._visibility &= -3, mi(l)) : Wn(l);
        break;
      default:
        Wn(l);
    }
  }
  function mi(l) {
    var t = l.deletions;
    if ((l.flags & 16) !== 0) {
      if (t !== null)
        for (var e = 0; e < t.length; e++) {
          var u = t[e];
          Tt = u, nv(
            u,
            l
          );
        }
      uv(l);
    }
    for (l = l.child; l !== null; ) {
      switch (t = l, t.tag) {
        case 0:
        case 11:
        case 15:
          Bu(8, t, t.return), mi(t);
          break;
        case 22:
          e = t.stateNode, e._visibility & 2 && (e._visibility &= -3, mi(t));
          break;
        default:
          mi(t);
      }
      l = l.sibling;
    }
  }
  function nv(l, t) {
    for (; Tt !== null; ) {
      var e = Tt;
      switch (e.tag) {
        case 0:
        case 11:
        case 15:
          Bu(8, e, t);
          break;
        case 23:
        case 22:
          if (e.memoizedState !== null && e.memoizedState.cachePool !== null) {
            var u = e.memoizedState.cachePool.pool;
            u != null && u.refCount++;
          }
          break;
        case 24:
          Hn(e.memoizedState.cache);
      }
      if (u = e.child, u !== null) u.return = e, Tt = u;
      else
        l: for (e = l; Tt !== null; ) {
          u = Tt;
          var a = u.sibling, n = u.return;
          if (wr(u), u === e) {
            Tt = null;
            break l;
          }
          if (a !== null) {
            a.return = n, Tt = a;
            break l;
          }
          Tt = n;
        }
    }
  }
  var em = {
    getCacheForType: function(l) {
      var t = _t(ot), e = t.data.get(l);
      return e === void 0 && (e = l(), t.data.set(l, e)), e;
    },
    cacheSignal: function() {
      return _t(ot).controller.signal;
    }
  }, um = typeof WeakMap == "function" ? WeakMap : Map, Tl = 0, Ul = null, fl = null, rl = 0, bl = 0, ue = null, Yu = !1, Ia = !1, b0 = !1, vu = 0, Il = 0, qu = 0, Ea = 0, yi = 0, ae = 0, ka = 0, $n = null, Ft = null, _0 = !1, gi = 0, fv = 0, hi = 1 / 0, Si = null, Gu = null, Ql = 0, Re = null, Ta = null, Ke = 0, z0 = 0, O0 = null, iv = null, Pa = null, ln = null, tn = null, In = 0, Ei = null;
  function ne() {
    return (Tl & 2) !== 0 && rl !== 0 ? rl & -rl : p.T !== null ? x0() : ce();
  }
  function cv() {
    if (ae === 0)
      if ((rl & 536870912) === 0 || al) {
        var l = Jl;
        Jl <<= 1, (Jl & 3932160) === 0 && (Jl = 262144), ae = l;
      } else ae = 536870912;
    return l = zt.current, l !== null && (l.flags |= 32), ae;
  }
  function en(l, t) {
    if (t != null) {
      var e = l.stateNode, u = e.ref;
      u === null && (u = e.ref = Qv(
        eu(l.memoizedProps, e)
      )), ln === null && (ln = []), ln.push(t.bind(null, u));
    }
  }
  function wt(l, t, e) {
    (l === Ul && (bl === 2 || bl === 9) || l.cancelPendingCommit !== null) && (un(l, 0), Xu(
      l,
      rl,
      ae,
      !1
    )), gt(l, e), ((Tl & 2) === 0 || l !== Ul) && (l === Ul && ((Tl & 2) === 0 && (Ea |= e), Il === 4 && Xu(
      l,
      rl,
      ae,
      !1
    )), Je(l));
  }
  function ov(l, t, e) {
    if ((Tl & 6) !== 0) throw Error(s(327));
    var u = !e && (t & 127) === 0 && (t & l.expiredLanes) === 0 || tt(l, t), a = u ? fm(l, t) : D0(l, t, !0), n = u;
    do {
      if (a === 0) {
        Ia && !u && Xu(l, t, 0, !1);
        break;
      } else {
        if (e = l.current.alternate, n && !am(e)) {
          a = D0(l, t, !1), n = !1;
          continue;
        }
        if (a === 2) {
          if (n = t, l.errorRecoveryDisabledLanes & n)
            var f = 0;
          else
            f = l.pendingLanes & -536870913, f = f !== 0 ? f : f & 536870912 ? 536870912 : 0;
          if (f !== 0) {
            t = f;
            l: {
              var c = l;
              a = $n;
              var v = c.current.memoizedState.isDehydrated;
              if (v && (un(c, f).flags |= 256), f = D0(
                c,
                f,
                !1
              ), f !== 2 && f !== 6) {
                if (b0 && !v) {
                  c.errorRecoveryDisabledLanes |= n, Ea |= n, a = 4;
                  break l;
                }
                n = Ft, Ft = a, n !== null && (Ft === null ? Ft = n : Ft.push.apply(
                  Ft,
                  n
                ));
              }
              a = f;
            }
            if (n = !1, a !== 2) continue;
          }
        }
        if (a === 1) {
          un(l, 0), Xu(l, t, 0, !0);
          break;
        }
        l: {
          switch (u = l, n = a, n) {
            case 0:
            case 1:
              throw Error(s(345));
            case 4:
              if ((t & 4194048) !== t && (t & 62914560) !== t)
                break;
            case 6:
              Xu(
                u,
                t,
                ae,
                !Yu
              );
              break l;
            case 2:
              Ft = null;
              break;
            case 3:
            case 5:
              break;
            default:
              throw Error(s(329));
          }
          if ((t & 62914560) === t && (a = gi + 300 - Ct(), 10 < a)) {
            if (Xu(
              u,
              t,
              ae,
              !Yu
            ), jl(u, 0, !0) !== 0) break l;
            Ke = t, u.timeoutHandle = J0(
              sv.bind(
                null,
                u,
                e,
                Ft,
                Si,
                _0,
                t,
                ae,
                Ea,
                ka,
                Yu,
                n,
                "Throttled",
                -0,
                0
              ),
              a
            );
            break l;
          }
          sv(
            u,
            e,
            Ft,
            Si,
            _0,
            t,
            ae,
            Ea,
            ka,
            Yu,
            n,
            null,
            -0,
            0
          );
        }
      }
      break;
    } while (!0);
    Je(l);
  }
  function sv(l, t, e, u, a, n, f, c, v, S, A, z, g, T) {
    l.timeoutHandle = -1;
    var R = t.subtreeFlags, Y = (n & 335544064) === n;
    if (z = null, (Y || R & 8192 || (R & 16785408) === 16785408) && (z = {
      stylesheets: null,
      count: 0,
      imgCount: 0,
      imgBytes: 0,
      suspenseyImages: [],
      waitingForImages: !0,
      waitingForViewTransition: !1,
      unsuspend: Ye
    }, ee = null, ev(
      t,
      n,
      z
    ), Y && (R = z, Y = l.containerInfo, Y = (Y.nodeType === 9 ? Y : Y.ownerDocument).__reactViewTransition, Y != null && (R.count++, R.waitingForViewTransition = !0, R = nf.bind(R), Y.finished.then(R, R))), R = (n & 62914560) === n ? gi - Ct() : (n & 4194048) === n ? fv - Ct() : 0, R = cy(
      z,
      R
    ), R !== null)) {
      Ke = n, l.cancelPendingCommit = R(
        Sv.bind(
          null,
          l,
          t,
          n,
          e,
          u,
          a,
          f,
          c,
          v,
          S,
          A,
          z,
          null,
          g,
          T
        )
      ), Xu(l, n, f, !S);
      return;
    }
    Sv(
      l,
      t,
      n,
      e,
      u,
      a,
      f,
      c,
      v,
      S,
      A,
      z
    );
  }
  function am(l) {
    for (var t = l; ; ) {
      var e = t.tag;
      if ((e === 0 || e === 11 || e === 15) && t.flags & 16384 && (e = t.updateQueue, e !== null && (e = e.stores, e !== null)))
        for (var u = 0; u < e.length; u++) {
          var a = e[u], n = a.getSnapshot;
          a = a.value;
          try {
            if (!le(n(), a)) return !1;
          } catch {
            return !1;
          }
        }
      if (e = t.child, t.subtreeFlags & 16384 && e !== null)
        e.return = t, t = e;
      else {
        if (t === l) break;
        for (; t.sibling === null; ) {
          if (t.return === null || t.return === l) return !0;
          t = t.return;
        }
        t.sibling.return = t.return, t = t.sibling;
      }
    }
    return !0;
  }
  function Xu(l, t, e, u) {
    t = Fl(l, t), t &= ~yi, t &= ~Ea, l.suspendedLanes |= t, l.pingedLanes &= ~t, u && (l.warmLanes |= t), u = l.expirationTimes;
    for (var a = t; 0 < a; ) {
      var n = 31 - I(a), f = 1 << n;
      u[n] = -1, a &= ~f;
    }
    e !== 0 && ft(l, e, t);
  }
  function Ti() {
    return (Tl & 6) === 0 ? (kn(0), !1) : !0;
  }
  function M0() {
    if (fl !== null) {
      if (bl === 0)
        var l = fl.return;
      else
        l = fl, fu = ia = null, Bc(l), Va = null, xn = 0, l = fl;
      for (; l !== null; )
        pr(l.alternate, l), l = l.return;
      fl = null;
    }
  }
  function un(l, t) {
    var e = l.timeoutHandle;
    return e !== -1 && (l.timeoutHandle = -1, Rm(e)), e = l.cancelPendingCommit, e !== null && (l.cancelPendingCommit = null, e()), Ke = 0, M0(), Ul = l, fl = e = au(l.current, null), rl = t, bl = 0, ue = null, Yu = !1, Ia = tt(l, t), b0 = !1, ka = ae = yi = Ea = qu = Il = 0, Ft = $n = null, _0 = !1, vu = Fl(l, t), Rf(), e;
  }
  function rv(l, t) {
    tl = null, p.H = Pf, t === Qa || t === Xf ? (t = Ss(), bl = 3) : t === Ac ? (t = Ss(), bl = 4) : bl = t === Wc ? 8 : t !== null && typeof t == "object" && typeof t.then == "function" ? 6 : 1, ue = t, fl === null && (Il = 1, li(
      l,
      ve(t, l.current)
    ));
  }
  function vv() {
    var l = zt.current;
    return l === null ? !0 : (rl & 4194048) === rl ? Ht === null : (rl & 62914560) === rl || (rl & 536870912) !== 0 ? l === Ht : !1;
  }
  function dv() {
    var l = p.H;
    return p.H = Pf, l === null ? Pf : l;
  }
  function mv() {
    var l = p.A;
    return p.A = em, l;
  }
  function Ai() {
    Il = 4, Yu || (rl & 4194048) !== rl && zt.current !== null || (Ia = !0), (qu & 134217727) === 0 && (Ea & 134217727) === 0 || Ul === null || Xu(
      Ul,
      rl,
      ae,
      !1
    );
  }
  function D0(l, t, e) {
    var u = Tl;
    Tl |= 2;
    var a = dv(), n = mv();
    (Ul !== l || rl !== t) && (Si = null, un(l, t)), t = !1;
    var f = Il;
    l: do
      try {
        if (bl !== 0 && fl !== null) {
          var c = fl, v = ue;
          switch (bl) {
            case 8:
              M0(), f = 6;
              break l;
            case 3:
            case 2:
            case 9:
            case 6:
              zt.current === null && (t = !0);
              var S = bl;
              if (bl = 0, ue = null, an(l, c, v, S), e && Ia) {
                f = 0;
                break l;
              }
              break;
            default:
              S = bl, bl = 0, ue = null, an(l, c, v, S);
          }
        }
        nm(), f = Il;
        break;
      } catch (A) {
        rv(l, A);
      }
    while (!0);
    return t && l.shellSuspendCounter++, fu = ia = null, Tl = u, p.H = a, p.A = n, fl === null && (Ul = null, rl = 0, Rf()), f;
  }
  function nm() {
    for (; fl !== null; ) yv(fl);
  }
  function fm(l, t) {
    var e = Tl;
    Tl |= 2;
    var u = dv(), a = mv();
    Ul !== l || rl !== t ? (Si = null, hi = Ct() + 500, un(l, t)) : Ia = tt(
      l,
      t
    );
    l: do
      try {
        if (bl !== 0 && fl !== null) {
          t = fl;
          var n = ue;
          t: switch (bl) {
            case 1:
              bl = 0, ue = null, an(l, t, n, 1);
              break;
            case 2:
            case 9:
              if (gs(n)) {
                bl = 0, ue = null, gv(t);
                break;
              }
              t = function() {
                bl !== 2 && bl !== 9 || Ul !== l || (bl = 7), Je(l);
              }, n.then(t, t);
              break l;
            case 3:
              bl = 7;
              break l;
            case 4:
              bl = 5;
              break l;
            case 7:
              gs(n) ? (bl = 0, ue = null, gv(t)) : (bl = 0, ue = null, an(l, t, n, 7));
              break;
            case 5:
              var f = null;
              switch (fl.tag) {
                case 26:
                  f = fl.memoizedState;
                case 5:
                case 27:
                  var c = fl;
                  if (f ? i1(f) : c.stateNode.complete) {
                    bl = 0, ue = null;
                    var v = c.sibling;
                    if (v !== null) fl = v;
                    else {
                      var S = c.return;
                      S !== null ? (fl = S, bi(S)) : fl = null;
                    }
                    break t;
                  }
              }
              bl = 0, ue = null, an(l, t, n, 5);
              break;
            case 6:
              bl = 0, ue = null, an(l, t, n, 6);
              break;
            case 8:
              M0(), Il = 6;
              break l;
            default:
              throw Error(s(462));
          }
        }
        im();
        break;
      } catch (A) {
        rv(l, A);
      }
    while (!0);
    return fu = ia = null, p.H = u, p.A = a, Tl = e, fl !== null ? 0 : (Ul = null, rl = 0, Rf(), Il);
  }
  function im() {
    for (; fl !== null && !pe(); )
      yv(fl);
  }
  function yv(l) {
    var t = Ur(l.alternate, l, vu);
    l.memoizedProps = l.pendingProps, t === null ? bi(l) : fl = t;
  }
  function gv(l) {
    var t = l, e = t.alternate;
    switch (t.tag) {
      case 15:
      case 0:
        t = zr(
          e,
          t,
          t.pendingProps,
          t.type,
          void 0,
          rl
        );
        break;
      case 11:
        t = zr(
          e,
          t,
          t.pendingProps,
          t.type.render,
          t.ref,
          rl
        );
        break;
      case 5:
        Bc(t);
        var u = t;
        u === St && (al ? (Bf(u), u.tag === 5 && u.stateNode != null && (Bl = u.stateNode)) : (Bf(u), al = !0));
      default:
        pr(e, t), t = fl = ns(t, vu), t = Ur(e, t, vu);
    }
    l.memoizedProps = l.pendingProps, t === null ? bi(l) : fl = t;
  }
  function an(l, t, e, u) {
    fu = ia = null, Bc(t), Va = null, xn = 0;
    var a = t.return;
    try {
      if (wd(
        l,
        a,
        t,
        e,
        rl
      )) {
        Il = 1, li(
          l,
          ve(e, l.current)
        ), fl = null;
        return;
      }
    } catch (n) {
      if (a !== null) throw fl = a, n;
      Il = 1, li(
        l,
        ve(e, l.current)
      ), fl = null;
      return;
    }
    t.flags & 32768 ? (al || u === 1 ? l = !0 : Ia || (rl & 536870912) !== 0 ? l = !1 : (Yu = l = !0, (u === 2 || u === 9 || u === 3 || u === 6) && (u = zt.current, u !== null && u.tag === 13 && (u.flags |= 16384))), hv(t, l)) : bi(t);
  }
  function bi(l) {
    var t = l;
    do {
      if ((t.flags & 32768) !== 0) {
        hv(
          t,
          Yu
        );
        return;
      }
      l = t.return;
      var e = kd(
        t.alternate,
        t,
        vu
      );
      if (e !== null) {
        fl = e;
        return;
      }
      if (t = t.sibling, t !== null) {
        fl = t;
        return;
      }
      fl = t = l;
    } while (t !== null);
    Il === 0 && (Il = 5);
  }
  function hv(l, t) {
    do {
      var e = Pd(l.alternate, l);
      if (e !== null) {
        e.flags &= 32767, fl = e;
        return;
      }
      if (e = l.return, e !== null && (e.flags |= 32768, e.subtreeFlags = 0, e.deletions = null), !t && (l = l.sibling, l !== null)) {
        fl = l;
        return;
      }
      fl = l = e;
    } while (l !== null);
    Il = 6, fl = null;
  }
  function Sv(l, t, e, u, a, n, f, c, v, S, A, z) {
    l.cancelPendingCommit = null;
    do
      _i();
    while (Ql !== 0);
    if ((Tl & 6) !== 0) throw Error(s(327));
    if (t !== null) {
      if (t === l.current) throw Error(s(177));
      l === Ul && (fl = Ul = null, rl = 0), Ta = t, Re = l, Ke = e, O0 = a, iv = u, cm(
        l,
        t,
        e,
        f,
        c,
        v,
        z
      );
    }
  }
  function cm(l, t, e, u, a, n, f) {
    var c = t.lanes | t.childLanes;
    if (z0 = c, c |= cc, Ut(
      l,
      e,
      c,
      u,
      a,
      n
    ), ln = null, (e & 335544064) === e ? (tn = Yd(l), u = 10262) : (tn = null, u = 10256), (t.subtreeFlags & u) !== 0 || (t.flags & u) !== 0 ? (l.callbackNode = null, l.callbackPriority = 0, mm(hu, function() {
      return U0(), null;
    })) : (l.callbackNode = null, l.callbackPriority = 0), ci = !1, u = (t.flags & 13878) !== 0, (t.subtreeFlags & 13878) !== 0 || u) {
      u = p.T, p.T = null, a = J.p, J.p = 2, n = Tl, Tl |= 4;
      try {
        lm(l, t, e);
      } finally {
        Tl = n, J.p = a, p.T = u;
      }
    }
    Ql = 1, ci ? Pa = Bm(
      f,
      l.containerInfo,
      tn,
      R0,
      N0,
      sm,
      C0,
      U0,
      om
    ) : (R0(), N0(), C0());
  }
  function om(l) {
    if (Ql !== 0) {
      var t = Re.onRecoverableError;
      t(l, { componentStack: null });
    }
  }
  function sm() {
    Ql === 3 && (Ql = 0, lv(Ta, Re), Ql = 4);
  }
  function R0() {
    if (Ql === 1) {
      Ql = 0;
      var l = Re, t = Ta, e = Ke, u = (t.flags & 13878) !== 0;
      if ((t.subtreeFlags & 13878) !== 0 || u) {
        u = p.T, p.T = null;
        var a = J.p;
        J.p = 2;
        var n = Tl;
        Tl |= 4;
        try {
          Fn = ri = !1, kr(t, l, e), e = V0;
          var f = Wo(l.containerInfo), c = e.focusedElem, v = e.selectionRange;
          if (f !== c && c && c.ownerDocument && wo(
            c.ownerDocument.documentElement,
            c
          )) {
            if (v !== null && uc(c)) {
              var S = v.start, A = v.end;
              if (A === void 0 && (A = S), "selectionStart" in c)
                c.selectionStart = S, c.selectionEnd = Math.min(
                  A,
                  c.value.length
                );
              else {
                var z = c.ownerDocument || document, g = z && z.defaultView || window;
                if (g.getSelection) {
                  var T = g.getSelection(), R = c.textContent.length, Y = Math.min(v.start, R), el = v.end === void 0 ? Y : Math.min(v.end, R);
                  !T.extend && Y > el && (f = el, el = Y, Y = f);
                  var h = Fo(
                    c,
                    Y
                  ), m = Fo(
                    c,
                    el
                  );
                  if (h && m && (T.rangeCount !== 1 || T.anchorNode !== h.node || T.anchorOffset !== h.offset || T.focusNode !== m.node || T.focusOffset !== m.offset)) {
                    var E = z.createRange();
                    E.setStart(h.node, h.offset), T.removeAllRanges(), Y > el ? (T.addRange(E), T.extend(m.node, m.offset)) : (E.setEnd(m.node, m.offset), T.addRange(E));
                  }
                }
              }
            }
            for (z = [], T = c; T = T.parentNode; )
              T.nodeType === 1 && z.push({
                element: T,
                left: T.scrollLeft,
                top: T.scrollTop
              });
            for (typeof c.focus == "function" && c.focus(), c = 0; c < z.length; c++) {
              var _ = z[c];
              _.element.scrollLeft = _.left, _.element.scrollTop = _.top;
            }
          }
          dn = !!Q0, V0 = Q0 = null;
        } finally {
          Tl = n, J.p = a, p.T = u;
        }
      }
      l.current = t, Ql = 2;
    }
  }
  function N0() {
    if (Ql === 2) {
      Ql = 0;
      var l = Re, t = Ta, e = (t.flags & 8772) !== 0;
      if ((t.subtreeFlags & 8772) !== 0 || e) {
        e = p.T, p.T = null;
        var u = J.p;
        J.p = 2;
        var a = Tl;
        Tl |= 4;
        try {
          Jr(l, t.alternate, t);
        } finally {
          Tl = a, J.p = u, p.T = e;
        }
      }
      Ql = 3;
    }
  }
  function C0() {
    if (Ql === 4 || Ql === 3) {
      Ql = 0;
      var l = Pa;
      Pa = null, df();
      var t = Re, e = Ta, u = Ke, a = iv, n = (u & 335544064) === u ? 10262 : 10256;
      if ((e.subtreeFlags & n) !== 0 || (e.flags & n) !== 0 ? Ql = 5 : (Ql = 0, Ta = Re = null, Ev(t, t.pendingLanes)), n = t.pendingLanes, n === 0 && (Gu = null), kt(u), e = e.stateNode, X && typeof X.onCommitFiberRoot == "function")
        try {
          X.onCommitFiberRoot(
            x,
            e,
            void 0,
            (e.current.flags & 128) === 128
          );
        } catch {
        }
      if (a !== null) {
        e = p.T, n = J.p, J.p = 2, p.T = null;
        try {
          for (var f = t.onRecoverableError, c = 0; c < a.length; c++) {
            var v = a[c];
            f(v.value, {
              componentStack: v.stack
            });
          }
        } finally {
          p.T = e, J.p = n;
        }
      }
      if (a = ln, f = tn, tn = null, a !== null && (ln = null, f === null && (f = []), l !== null))
        for (v = 0; v < a.length; v++)
          e = (0, a[v])(
            f
          ), e !== void 0 && l.finished.finally(e);
      (Ke & 3) !== 0 && _i(), Je(t), n = t.pendingLanes, (u & 261930) !== 0 && (n & 42) !== 0 ? t === Ei ? In++ : (In = 0, Ei = t) : (In = 0, Ei = null), kn(0);
    }
  }
  function Ev(l, t) {
    (l.pooledCacheLanes &= t) === 0 && (t = l.pooledCache, t != null && (l.pooledCache = null, Hn(t)));
  }
  function _i() {
    return Pa !== null && (Pa.skipTransition(), Pa = null), R0(), N0(), C0(), U0();
  }
  function U0() {
    if (Ql !== 5) return !1;
    var l = Re, t = z0;
    z0 = 0;
    var e = kt(Ke), u = p.T, a = J.p;
    try {
      J.p = 32 > e ? 32 : e, p.T = null, e = O0, O0 = null;
      var n = Re, f = Ke;
      if (Ql = 0, Ta = Re = null, Ke = 0, (Tl & 6) !== 0) throw Error(s(331));
      var c = Tl;
      if (Tl |= 4, av(n.current), tv(
        n,
        n.current,
        f,
        e
      ), Tl = c, kn(0, !1), X && typeof X.onPostCommitFiberRoot == "function")
        try {
          X.onPostCommitFiberRoot(x, n);
        } catch {
        }
      return !0;
    } finally {
      J.p = a, p.T = u, Ev(l, t);
    }
  }
  function Tv(l, t, e) {
    t = ve(e, t), t = wc(l.stateNode, t, 2), l = Cu(l, t, 2), l !== null && (gt(l, 2), Je(l));
  }
  function _l(l, t, e) {
    if (l.tag === 3)
      Tv(l, l, e);
    else
      for (; t !== null; ) {
        if (t.tag === 3) {
          Tv(
            t,
            l,
            e
          );
          break;
        } else if (t.tag === 1) {
          var u = t.stateNode;
          if (typeof t.type.getDerivedStateFromError == "function" || typeof u.componentDidCatch == "function" && (Gu === null || !Gu.has(u))) {
            l = ve(e, l), e = gr(2), u = Cu(t, e, 2), u !== null && (hr(
              e,
              u,
              t,
              l
            ), gt(u, 2), Je(u));
            break;
          }
        }
        t = t.return;
      }
  }
  function H0(l, t, e) {
    var u = l.pingCache;
    if (u === null) {
      u = l.pingCache = new um();
      var a = /* @__PURE__ */ new Set();
      u.set(t, a);
    } else
      a = u.get(t), a === void 0 && (a = /* @__PURE__ */ new Set(), u.set(t, a));
    a.has(e) || (b0 = !0, a.add(e), l = rm.bind(null, l, t, e), t.then(l, l));
  }
  function rm(l, t, e) {
    var u = l.pingCache;
    u !== null && u.delete(t), l.pingedLanes |= l.suspendedLanes & e, l.warmLanes &= ~e, Ul === l && (rl & e) === e && ((Il === 4 || Il === 3 && (rl & 62914560) === rl && 300 > Ct() - gi) && (Tl & 2) === 0 ? un(l, 0) : yi |= e, ka === rl && (ka = 0)), Je(l);
  }
  function Av(l, t) {
    t === 0 && (t = nt()), l = aa(l, t), l !== null && (gt(l, t), Je(l));
  }
  function vm(l) {
    var t = l.memoizedState, e = 0;
    t !== null && (e = t.retryLane), Av(l, e);
  }
  function dm(l, t) {
    var e = 0;
    switch (l.tag) {
      case 31:
      case 13:
        var u = l.stateNode, a = l.memoizedState;
        a !== null && (e = a.retryLane);
        break;
      case 19:
        u = l.stateNode;
        break;
      case 22:
        u = l.stateNode._retryCache;
        break;
      default:
        throw Error(s(314));
    }
    u !== null && u.delete(t), Av(l, e);
  }
  function mm(l, t) {
    return Oa(l, t);
  }
  var nn = null, fn = null, p0 = !1, zi = !1, B0 = !1, ju = 0;
  function Je(l) {
    l !== fn && l.next === null && (fn === null ? nn = fn = l : fn = fn.next = l), zi = !0, p0 || (p0 = !0, gm());
  }
  function kn(l, t) {
    if (!B0 && zi) {
      B0 = !0;
      do
        for (var e = !1, u = nn; u !== null; ) {
          if (l !== 0) {
            var a = u.pendingLanes;
            if (a === 0) var n = 0;
            else {
              var f = u.suspendedLanes, c = u.pingedLanes;
              n = (1 << 31 - I(42 | l) + 1) - 1, n &= a & ~(f & ~c), n = n & 201326741 ? n & 201326741 | 1 : n ? n | 2 : 0;
            }
            n !== 0 && (e = !0, Ov(u, n));
          } else
            n = rl, n = jl(
              u,
              u === Ul ? n : 0,
              u.cancelPendingCommit !== null || u.timeoutHandle !== -1
            ), (n & 3) === 0 || tt(u, n) || (e = !0, Ov(u, n));
          u = u.next;
        }
      while (e);
      B0 = !1;
    }
  }
  function ym() {
    bv();
  }
  function bv() {
    zi = p0 = !1;
    var l = 0;
    ju !== 0 && Dm() && (l = ju);
    for (var t = Ct(), e = null, u = nn; u !== null; ) {
      var a = u.next, n = _v(u, t);
      n === 0 ? (u.next = null, e === null ? nn = a : e.next = a, a === null && (fn = e)) : (e = u, (l !== 0 || (n & 3) !== 0) && (zi = !0)), u = a;
    }
    Ql !== 0 && Ql !== 5 || kn(l), ju !== 0 && (ju = 0);
  }
  function _v(l, t) {
    for (var e = l.suspendedLanes, u = l.pingedLanes, a = l.expirationTimes, n = l.pendingLanes & -62914561; 0 < n; ) {
      var f = 31 - I(n), c = 1 << f, v = a[f];
      v === -1 ? ((c & e) === 0 || (c & u) !== 0) && (a[f] = Ll(c, t)) : v <= t && (l.expiredLanes |= c), n &= ~c;
    }
    if (t = Ul, e = rl, e = jl(
      l,
      l === t ? e : 0,
      l.cancelPendingCommit !== null || l.timeoutHandle !== -1
    ), u = l.callbackNode, e === 0 || l === t && (bl === 2 || bl === 9) || l.cancelPendingCommit !== null)
      return u !== null && u !== null && He(u), l.callbackNode = null, l.callbackPriority = 0;
    if ((e & 3) === 0 || tt(l, e)) {
      if (t = e & -e, t === l.callbackPriority) return t;
      switch (u !== null && He(u), kt(e)) {
        case 2:
        case 8:
          e = Ma;
          break;
        case 32:
          e = hu;
          break;
        case 268435456:
          e = Sn;
          break;
        default:
          e = hu;
      }
      return u = zv.bind(null, l), e = Oa(e, u), l.callbackPriority = t, l.callbackNode = e, t;
    }
    return u !== null && u !== null && He(u), l.callbackPriority = 2, l.callbackNode = null, 2;
  }
  function zv(l, t) {
    if (Ql !== 0 && Ql !== 5)
      return l.callbackNode = null, l.callbackPriority = 0, null;
    var e = l.callbackNode;
    if (_i() && l.callbackNode !== e)
      return null;
    var u = rl;
    return u = jl(
      l,
      l === Ul ? u : 0,
      l.cancelPendingCommit !== null || l.timeoutHandle !== -1
    ), u === 0 ? null : (ov(l, u, t), _v(l, Ct()), l.callbackNode != null && l.callbackNode === e ? zv.bind(null, l) : null);
  }
  function Ov(l, t) {
    if (_i()) return null;
    ov(l, t, !0);
  }
  function gm() {
    Nm(function() {
      (Tl & 6) !== 0 ? Oa(
        ku,
        ym
      ) : bv();
    });
  }
  function x0() {
    if (ju === 0) {
      var l = sa;
      l === 0 && (l = ql, ql <<= 1, (ql & 261888) === 0 && (ql = 256)), ju = l;
    }
    return ju;
  }
  function Mv(l) {
    return l == null || typeof l == "symbol" || typeof l == "boolean" ? null : typeof l == "function" ? l : Tf(l);
  }
  function hm(l, t, e, u, a) {
    if (t === "submit" && e && e.stateNode === a) {
      var n = Mv(
        (a[El] || null).action
      ), f = u.submitter;
      f && (t = (t = f[El] || null) ? Mv(t.formAction) : f.getAttribute("formAction"), t !== null && (n = t, f = null));
      var c = new zf(
        "action",
        "action",
        null,
        u,
        a
      );
      l.push({
        event: c,
        listeners: [
          {
            instance: null,
            listener: function() {
              if (u.defaultPrevented) {
                if (ju !== 0) {
                  var v = new FormData(a, f);
                  Vc(
                    e,
                    {
                      pending: !0,
                      data: v,
                      method: a.method,
                      action: n
                    },
                    null,
                    v
                  );
                }
              } else
                typeof n == "function" && (c.preventDefault(), v = new FormData(a, f), Vc(
                  e,
                  {
                    pending: !0,
                    data: v,
                    method: a.method,
                    action: n
                  },
                  n,
                  v
                ));
            },
            currentTarget: a
          }
        ]
      });
    }
  }
  for (var Y0 = 0; Y0 < ic.length; Y0++) {
    var q0 = ic[Y0], Sm = q0.toLowerCase(), Em = q0[0].toUpperCase() + q0.slice(1);
    ze(
      Sm,
      "on" + Em
    );
  }
  ze(ko, "onAnimationEnd"), ze(Po, "onAnimationIteration"), ze(ls, "onAnimationStart"), ze("dblclick", "onDoubleClick"), ze("focusin", "onFocus"), ze("focusout", "onBlur"), ze(Rd, "onTransitionRun"), ze(Nd, "onTransitionStart"), ze(Cd, "onTransitionCancel"), ze(ts, "onTransitionEnd"), Pe("onMouseEnter", ["mouseout", "mouseover"]), Pe("onMouseLeave", ["mouseout", "mouseover"]), Pe("onPointerEnter", ["pointerout", "pointerover"]), Pe("onPointerLeave", ["pointerout", "pointerover"]), oe(
    "onChange",
    "change click focusin focusout input keydown keyup selectionchange".split(" ")
  ), oe(
    "onSelect",
    "focusout contextmenu dragend focusin keydown keyup mousedown mouseup selectionchange".split(
      " "
    )
  ), oe("onBeforeInput", [
    "compositionend",
    "keypress",
    "textInput",
    "paste"
  ]), oe(
    "onCompositionEnd",
    "compositionend focusout keydown keypress keyup mousedown".split(" ")
  ), oe(
    "onCompositionStart",
    "compositionstart focusout keydown keypress keyup mousedown".split(" ")
  ), oe(
    "onCompositionUpdate",
    "compositionupdate focusout keydown keypress keyup mousedown".split(" ")
  );
  var Pn = "abort canplay canplaythrough durationchange emptied encrypted ended error loadeddata loadedmetadata loadstart pause play playing progress ratechange resize seeked seeking stalled suspend timeupdate volumechange waiting".split(
    " "
  ), Tm = new Set(
    "beforetoggle cancel close invalid load scroll scrollend toggle".split(" ").concat(Pn)
  );
  function Dv(l, t) {
    t = (t & 4) !== 0;
    for (var e = 0; e < l.length; e++) {
      var u = l[e], a = u.event;
      u = u.listeners;
      l: {
        var n = void 0;
        if (t)
          for (var f = u.length - 1; 0 <= f; f--) {
            var c = u[f], v = c.instance, S = c.currentTarget;
            if (c = c.listener, v !== n && a.isPropagationStopped())
              break l;
            n = c, a.currentTarget = S;
            try {
              n(a);
            } catch (A) {
              Df(A);
            }
            a.currentTarget = null, n = v;
          }
        else
          for (f = 0; f < u.length; f++) {
            if (c = u[f], v = c.instance, S = c.currentTarget, c = c.listener, v !== n && a.isPropagationStopped())
              break l;
            n = c, a.currentTarget = S;
            try {
              n(a);
            } catch (A) {
              Df(A);
            }
            a.currentTarget = null, n = v;
          }
      }
    }
  }
  function il(l, t) {
    var e = t[Ml];
    e === void 0 && (e = t[Ml] = /* @__PURE__ */ new Set());
    var u = l + "__bubble";
    e.has(u) || (Rv(t, l, 2, !1), e.add(u));
  }
  function G0(l, t, e) {
    var u = 0;
    t && (u |= 4), Rv(
      e,
      l,
      u,
      t
    );
  }
  var Oi = "_reactListening" + Math.random().toString(36).slice(2);
  function X0(l) {
    if (!l[Oi]) {
      l[Oi] = !0, En.forEach(function(e) {
        e !== "selectionchange" && (Tm.has(e) || G0(e, !1, l), G0(e, !0, l));
      });
      var t = l.nodeType === 9 ? l : l.ownerDocument;
      t === null || t[Oi] || (t[Oi] = !0, G0("selectionchange", !1, t));
    }
  }
  function Rv(l, t, e, u) {
    switch (h1(t)) {
      case 2:
        var a = vy;
        break;
      case 8:
        a = dy;
        break;
      default:
        a = no;
    }
    e = a.bind(
      null,
      t,
      e,
      l
    ), a = void 0, !Fi || t !== "touchstart" && t !== "touchmove" && t !== "wheel" || (a = !0), u ? a !== void 0 ? l.addEventListener(t, e, {
      capture: !0,
      passive: a
    }) : l.addEventListener(t, e, !0) : a !== void 0 ? l.addEventListener(t, e, {
      passive: a
    }) : l.addEventListener(t, e, !1);
  }
  function j0(l, t, e, u, a) {
    var n = u;
    if ((t & 1) === 0 && (t & 2) === 0 && u !== null)
      l: for (; ; ) {
        if (u === null) return;
        var f = u.tag;
        if (f === 3 || f === 4) {
          var c = u.stateNode.containerInfo;
          if (c === a) break;
          if (f === 4)
            for (f = u.return; f !== null; ) {
              var v = f.tag;
              if ((v === 3 || v === 4) && f.stateNode.containerInfo === a)
                return;
              f = f.return;
            }
          for (; c !== null; ) {
            if (f = ke(c), f === null) return;
            if (v = f.tag, v === 5 || v === 6 || v === 26 || v === 27) {
              u = n = f;
              continue l;
            }
            c = c.parentNode;
          }
        }
        u = u.return;
      }
    Ro(function() {
      var S = n, A = Ki(e), z = [];
      l: {
        var g = es.get(l);
        if (g !== void 0) {
          var T = zf, R = l;
          switch (l) {
            case "keypress":
              if (bf(e) === 0) break l;
            case "keydown":
            case "keyup":
              T = ad;
              break;
            case "focusin":
              R = "focus", T = Ii;
              break;
            case "focusout":
              R = "blur", T = Ii;
              break;
            case "beforeblur":
            case "afterblur":
              T = Ii;
              break;
            case "click":
              if (e.button === 2) break l;
            case "auxclick":
            case "dblclick":
            case "mousedown":
            case "mousemove":
            case "mouseup":
            case "mouseout":
            case "mouseover":
            case "contextmenu":
              T = Uo;
              break;
            case "drag":
            case "dragend":
            case "dragenter":
            case "dragexit":
            case "dragleave":
            case "dragover":
            case "dragstart":
            case "drop":
              T = J1;
              break;
            case "touchcancel":
            case "touchend":
            case "touchmove":
            case "touchstart":
              T = od;
              break;
            case ko:
            case Po:
            case ls:
              T = W1;
              break;
            case ts:
              T = rd;
              break;
            case "scroll":
            case "scrollend":
              T = Z1;
              break;
            case "wheel":
              T = dd;
              break;
            case "copy":
            case "cut":
            case "paste":
              T = I1;
              break;
            case "gotpointercapture":
            case "lostpointercapture":
            case "pointercancel":
            case "pointerdown":
            case "pointermove":
            case "pointerout":
            case "pointerover":
            case "pointerup":
              T = po;
              break;
            case "submit":
              T = id;
              break;
            case "toggle":
            case "beforetoggle":
              T = yd;
          }
          var Y = (t & 4) !== 0, el = !Y && (l === "scroll" || l === "scrollend"), h = Y ? g !== null ? g + "Capture" : null : g;
          Y = [];
          for (var m = S, E; m !== null; ) {
            var _ = m;
            if (E = _.stateNode, _ = _.tag, _ !== 5 && _ !== 26 && _ !== 27 || E === null || h === null || (_ = An(m, h), _ != null && Y.push(
              lf(m, _, E)
            )), el) break;
            m = m.return;
          }
          0 < Y.length && (g = new T(
            g,
            R,
            null,
            e,
            A
          ), z.push({ event: g, listeners: Y }));
        }
      }
      if ((t & 7) === 0) {
        l: {
          if (T = l === "mouseover" || l === "pointerover", g = l === "mouseout" || l === "pointerout", T && e !== Zi && (R = e.relatedTarget || e.fromElement) && (ke(R) || R[et]))
            break l;
          (g || T) && (R = A.window === A ? A : (T = A.ownerDocument) ? T.defaultView || T.parentWindow : window, g ? (T = e.relatedTarget || e.toElement, g = S, T = T ? ke(T) : null, T !== null && (el = M(T), Y = T.tag, T !== el || Y !== 5 && Y !== 27 && Y !== 6) && (T = null)) : (g = null, T = S), g !== T && (Y = Uo, _ = "onMouseLeave", h = "onMouseEnter", m = "mouse", (l === "pointerout" || l === "pointerover") && (Y = po, _ = "onPointerLeave", h = "onPointerEnter", m = "pointer"), el = g == null ? R : Pu(g), E = T == null ? R : Pu(T), R = new Y(
            _,
            m + "leave",
            g,
            e,
            A
          ), R.target = el, R.relatedTarget = E, _ = null, ke(A) === S && (Y = new Y(
            h,
            m + "enter",
            T,
            e,
            A
          ), Y.target = E, Y.relatedTarget = el, _ = Y), el = _, Y = g && T ? at(
            g,
            T,
            Am
          ) : null, g !== null && Nv(
            z,
            R,
            g,
            Y,
            !1
          ), T !== null && el !== null && Nv(
            z,
            el,
            T,
            Y,
            !0
          )));
        }
        l: {
          if (g = S ? Pu(S) : window, T = g.nodeName && g.nodeName.toLowerCase(), T === "select" || T === "input" && g.type === "file")
            var B = Lo;
          else if (Xo(g))
            if (Qo)
              B = Od;
            else {
              B = _d;
              var vl = bd;
            }
          else
            T = g.nodeName, !T || T.toLowerCase() !== "input" || g.type !== "checkbox" && g.type !== "radio" ? S && Vi(S.elementType) && (B = Lo) : B = zd;
          if (B && (B = B(l, S))) {
            jo(
              z,
              B,
              e,
              A
            );
            break l;
          }
          vl && vl(l, g, S);
        }
        switch (vl = S ? Pu(S) : window, l) {
          case "focusin":
            (Xo(vl) || vl.contentEditable === "true") && (Ba = vl, ac = S, Nn = null);
            break;
          case "focusout":
            Nn = ac = Ba = null;
            break;
          case "mousedown":
            nc = !0;
            break;
          case "contextmenu":
          case "mouseup":
          case "dragend":
            nc = !1, $o(z, e, A);
            break;
          case "selectionchange":
            if (Dd) break;
          case "keydown":
          case "keyup":
            $o(z, e, A);
        }
        var j;
        if (Pi)
          l: {
            switch (l) {
              case "compositionstart":
                var F = "onCompositionStart";
                break l;
              case "compositionend":
                F = "onCompositionEnd";
                break l;
              case "compositionupdate":
                F = "onCompositionUpdate";
                break l;
            }
            F = void 0;
          }
        else
          pa ? qo(l, e) && (F = "onCompositionEnd") : l === "keydown" && e.keyCode === 229 && (F = "onCompositionStart");
        F && (Bo && e.locale !== "ko" && (pa || F !== "onCompositionStart" ? F === "onCompositionEnd" && pa && (j = No()) : (Au = A, wi = "value" in Au ? Au.value : Au.textContent, pa = !0)), vl = Mi(S, F), 0 < vl.length && (F = new Ho(
          F,
          l,
          null,
          e,
          A
        ), z.push({ event: F, listeners: vl }), j ? F.data = j : (j = Go(e), j !== null && (F.data = j)))), (j = hd ? Sd(l, e) : Ed(l, e)) && (F = Mi(S, "onBeforeInput"), 0 < F.length && (vl = new Ho(
          "onBeforeInput",
          "beforeinput",
          null,
          e,
          A
        ), z.push({
          event: vl,
          listeners: F
        }), vl.data = j)), hm(
          z,
          l,
          S,
          e,
          A
        );
      }
      Dv(z, t);
    });
  }
  function lf(l, t, e) {
    return {
      instance: l,
      listener: t,
      currentTarget: e
    };
  }
  function Mi(l, t) {
    for (var e = t + "Capture", u = []; l !== null; ) {
      var a = l, n = a.stateNode;
      if (a = a.tag, a !== 5 && a !== 26 && a !== 27 || n === null || (a = An(l, e), a != null && u.unshift(
        lf(l, a, n)
      ), a = An(l, t), a != null && u.push(
        lf(l, a, n)
      )), l.tag === 3) return u;
      l = l.return;
    }
    return [];
  }
  function Am(l) {
    if (l === null) return null;
    do
      l = l.return;
    while (l && l.tag !== 5 && l.tag !== 27);
    return l || null;
  }
  function Nv(l, t, e, u, a) {
    for (var n = t._reactName, f = []; e !== null && e !== u; ) {
      var c = e, v = c.alternate, S = c.stateNode;
      if (c = c.tag, v !== null && v === u) break;
      c !== 5 && c !== 26 && c !== 27 || S === null || (v = S, a ? (S = An(e, n), S != null && f.unshift(
        lf(e, S, v)
      )) : a || (S = An(e, n), S != null && f.push(
        lf(e, S, v)
      ))), e = e.return;
    }
    f.length !== 0 && l.push({ event: t, listeners: f });
  }
  var bm = /\r\n?/g, _m = /\u0000|\uFFFD/g;
  function Cv(l) {
    return (typeof l == "string" ? l : "" + l).replace(bm, `
`).replace(_m, "");
  }
  function Uv(l, t) {
    return t = Cv(t), Cv(l) === t;
  }
  function zl(l, t, e, u, a, n) {
    switch (e) {
      case "children":
        if (typeof u == "string")
          t === "body" || t === "textarea" && u === "" || Ca(l, u);
        else if (typeof u == "number" || typeof u == "bigint")
          t !== "body" && Ca(l, "" + u);
        else return;
        break;
      case "className":
        Ef(l, "class", u);
        break;
      case "tabIndex":
        Ef(l, "tabindex", u);
        break;
      case "dir":
      case "role":
      case "viewBox":
      case "width":
      case "height":
        Ef(l, e, u);
        break;
      case "style":
        Mo(l, u, n);
        return;
      case "data":
        if (t !== "object") {
          Ef(l, "data", u);
          break;
        }
      case "src":
      case "href":
        if (u === "" && (t !== "a" || e !== "href")) {
          l.removeAttribute(e);
          break;
        }
        if (u == null || typeof u == "function" || typeof u == "symbol" || typeof u == "boolean") {
          l.removeAttribute(e);
          break;
        }
        u = Tf(u), l.setAttribute(e, u);
        break;
      case "action":
      case "formAction":
        if (typeof u == "function") {
          l.setAttribute(
            e,
            "javascript:throw new Error('A React form was unexpectedly submitted. If you called form.submit() manually, consider using form.requestSubmit() instead. If you\\'re trying to use event.stopPropagation() in a submit event handler, consider also calling event.preventDefault().')"
          );
          break;
        } else
          typeof n == "function" && (e === "formAction" ? (t !== "input" && zl(l, t, "name", a.name, a, null), zl(
            l,
            t,
            "formEncType",
            a.formEncType,
            a,
            null
          ), zl(
            l,
            t,
            "formMethod",
            a.formMethod,
            a,
            null
          ), zl(
            l,
            t,
            "formTarget",
            a.formTarget,
            a,
            null
          )) : (zl(l, t, "encType", a.encType, a, null), zl(l, t, "method", a.method, a, null), zl(l, t, "target", a.target, a, null)));
        if (u == null || typeof u == "symbol" || typeof u == "boolean") {
          l.removeAttribute(e);
          break;
        }
        u = Tf(u), l.setAttribute(e, u);
        break;
      case "onClick":
        u != null && (l.onclick = Ye);
        return;
      case "onScroll":
        u != null && il("scroll", l);
        return;
      case "onScrollEnd":
        u != null && il("scrollend", l);
        return;
      case "dangerouslySetInnerHTML":
        if (u != null) {
          if (typeof u != "object" || !("__html" in u))
            throw Error(s(61));
          if (e = u.__html, e != null) {
            if (a.children != null) throw Error(s(60));
            (n != null ? n.__html : void 0) !== e && (l.innerHTML = e);
          }
        }
        break;
      case "multiple":
        l.multiple = u && typeof u != "function" && typeof u != "symbol";
        break;
      case "muted":
        l.muted = u && typeof u != "function" && typeof u != "symbol";
        break;
      case "suppressContentEditableWarning":
      case "suppressHydrationWarning":
      case "defaultValue":
      case "defaultChecked":
      case "innerHTML":
      case "ref":
        break;
      case "autoFocus":
        break;
      case "xlinkHref":
        if (u == null || typeof u == "function" || typeof u == "boolean" || typeof u == "symbol") {
          l.removeAttribute("xlink:href");
          break;
        }
        e = Tf(u), l.setAttributeNS(
          "http://www.w3.org/1999/xlink",
          "xlink:href",
          e
        );
        break;
      case "contentEditable":
      case "spellCheck":
      case "draggable":
      case "value":
      case "autoReverse":
      case "externalResourcesRequired":
      case "focusable":
      case "preserveAlpha":
        u != null && typeof u != "function" && typeof u != "symbol" ? l.setAttribute(e, u) : l.removeAttribute(e);
        break;
      case "inert":
      case "allowFullScreen":
      case "async":
      case "autoPlay":
      case "controls":
      case "credentialless":
      case "default":
      case "defer":
      case "disabled":
      case "disablePictureInPicture":
      case "disableRemotePlayback":
      case "formNoValidate":
      case "hidden":
      case "loop":
      case "noModule":
      case "noValidate":
      case "open":
      case "playsInline":
      case "readOnly":
      case "required":
      case "reversed":
      case "scoped":
      case "seamless":
      case "itemScope":
        u && typeof u != "function" && typeof u != "symbol" ? l.setAttribute(e, "") : l.removeAttribute(e);
        break;
      case "capture":
      case "download":
        u === !0 ? l.setAttribute(e, "") : u !== !1 && u != null && typeof u != "function" && typeof u != "symbol" ? l.setAttribute(e, u) : l.removeAttribute(e);
        break;
      case "cols":
      case "rows":
      case "size":
      case "span":
        u != null && typeof u != "function" && typeof u != "symbol" && !isNaN(u) && 1 <= u ? l.setAttribute(e, u) : l.removeAttribute(e);
        break;
      case "rowSpan":
      case "start":
        u == null || typeof u == "function" || typeof u == "symbol" || isNaN(u) ? l.removeAttribute(e) : l.setAttribute(e, u);
        break;
      case "popover":
        il("beforetoggle", l), il("toggle", l), Sf(l, "popover", u);
        break;
      case "xlinkActuate":
        lu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:actuate",
          u
        );
        break;
      case "xlinkArcrole":
        lu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:arcrole",
          u
        );
        break;
      case "xlinkRole":
        lu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:role",
          u
        );
        break;
      case "xlinkShow":
        lu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:show",
          u
        );
        break;
      case "xlinkTitle":
        lu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:title",
          u
        );
        break;
      case "xlinkType":
        lu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:type",
          u
        );
        break;
      case "xmlBase":
        lu(
          l,
          "http://www.w3.org/XML/1998/namespace",
          "xml:base",
          u
        );
        break;
      case "xmlLang":
        lu(
          l,
          "http://www.w3.org/XML/1998/namespace",
          "xml:lang",
          u
        );
        break;
      case "xmlSpace":
        lu(
          l,
          "http://www.w3.org/XML/1998/namespace",
          "xml:space",
          u
        );
        break;
      case "is":
        Sf(l, "is", u);
        break;
      case "innerText":
      case "textContent":
        return;
      default:
        if (!(2 < e.length) || e[0] !== "o" && e[0] !== "O" || e[1] !== "n" && e[1] !== "N")
          e = Q1.get(e) || e, Sf(l, e, u);
        else return;
    }
    sl = !0;
  }
  function L0(l, t, e, u, a, n) {
    switch (e) {
      case "style":
        Mo(l, u, n);
        return;
      case "dangerouslySetInnerHTML":
        if (u != null) {
          if (typeof u != "object" || !("__html" in u))
            throw Error(s(61));
          if (e = u.__html, e != null) {
            if (a.children != null) throw Error(s(60));
            (n != null ? n.__html : void 0) !== e && (l.innerHTML = e);
          }
        }
        break;
      case "children":
        if (typeof u == "string") Ca(l, u);
        else if (typeof u == "number" || typeof u == "bigint")
          Ca(l, "" + u);
        else return;
        break;
      case "onScroll":
        u != null && il("scroll", l);
        return;
      case "onScrollEnd":
        u != null && il("scrollend", l);
        return;
      case "onClick":
        u != null && (l.onclick = Ye);
        return;
      case "suppressContentEditableWarning":
      case "suppressHydrationWarning":
      case "innerHTML":
      case "ref":
        return;
      case "innerText":
      case "textContent":
        return;
      default:
        if (!hf.hasOwnProperty(e))
          l: {
            if (e[0] === "o" && e[1] === "n" && (a = e.endsWith("Capture"), n = e.slice(2, a ? e.length - 7 : void 0), t = l[El] || null, t = t != null ? t[e] : null, typeof t == "function" && l.removeEventListener(n, t, a), typeof u == "function")) {
              typeof t != "function" && t !== null && (e in l ? l[e] = null : l.hasAttribute(e) && l.removeAttribute(e)), l.addEventListener(n, u, a);
              break l;
            }
            sl = !0, e in l ? l[e] = u : u === !0 ? l.setAttribute(e, "") : Sf(l, e, u);
          }
        return;
    }
    sl = !0;
  }
  function Dt(l, t, e) {
    switch (t) {
      case "div":
      case "span":
      case "svg":
      case "path":
      case "a":
      case "g":
      case "p":
      case "li":
        break;
      case "img":
        il("error", l), il("load", l);
        var u = !1, a = !1, n;
        for (n in e)
          if (e.hasOwnProperty(n)) {
            var f = e[n];
            if (f != null)
              switch (n) {
                case "src":
                  u = !0;
                  break;
                case "srcSet":
                  a = !0;
                  break;
                case "children":
                case "dangerouslySetInnerHTML":
                  throw Error(s(137, t));
                default:
                  zl(l, t, n, f, e, null);
              }
          }
        a && zl(l, t, "srcSet", e.srcSet, e, null), u && zl(l, t, "src", e.src, e, null);
        return;
      case "input":
        il("invalid", l);
        var c = n = f = a = null, v = null, S = null;
        for (u in e)
          if (e.hasOwnProperty(u)) {
            var A = e[u];
            if (A != null)
              switch (u) {
                case "name":
                  a = A;
                  break;
                case "type":
                  f = A;
                  break;
                case "checked":
                  v = A;
                  break;
                case "defaultChecked":
                  S = A;
                  break;
                case "value":
                  n = A;
                  break;
                case "defaultValue":
                  c = A;
                  break;
                case "children":
                case "dangerouslySetInnerHTML":
                  if (A != null)
                    throw Error(s(137, t));
                  break;
                default:
                  zl(l, t, u, A, e, null);
              }
          }
        bo(
          l,
          n,
          c,
          v,
          S,
          f,
          a,
          !1
        );
        return;
      case "select":
        il("invalid", l), u = f = n = null;
        for (a in e)
          if (e.hasOwnProperty(a) && (c = e[a], c != null))
            switch (a) {
              case "value":
                n = c;
                break;
              case "defaultValue":
                f = c;
                break;
              case "multiple":
                u = c;
              default:
                zl(l, t, a, c, e, null);
            }
        t = n, e = f, l.multiple = !!u, t != null ? Na(l, !!u, t, !1) : e != null && Na(l, !!u, e, !0);
        return;
      case "textarea":
        il("invalid", l), n = a = u = null;
        for (f in e)
          if (e.hasOwnProperty(f) && (c = e[f], c != null))
            switch (f) {
              case "value":
                u = c;
                break;
              case "defaultValue":
                a = c;
                break;
              case "children":
                n = c;
                break;
              case "dangerouslySetInnerHTML":
                if (c != null) throw Error(s(91));
                break;
              default:
                zl(l, t, f, c, e, null);
            }
        zo(l, u, a, n);
        return;
      case "option":
        for (v in e)
          if (e.hasOwnProperty(v) && (u = e[v], u != null))
            switch (v) {
              case "selected":
                l.selected = u && typeof u != "function" && typeof u != "symbol";
                break;
              default:
                zl(l, t, v, u, e, null);
            }
        return;
      case "dialog":
        il("beforetoggle", l), il("toggle", l), il("cancel", l), il("close", l);
        break;
      case "iframe":
      case "object":
        il("load", l);
        break;
      case "video":
      case "audio":
        for (u = 0; u < Pn.length; u++)
          il(Pn[u], l);
        break;
      case "image":
        il("error", l), il("load", l);
        break;
      case "details":
        il("toggle", l);
        break;
      case "embed":
      case "source":
      case "link":
        il("error", l), il("load", l);
      case "area":
      case "base":
      case "br":
      case "col":
      case "hr":
      case "keygen":
      case "meta":
      case "param":
      case "track":
      case "wbr":
      case "menuitem":
        for (S in e)
          if (e.hasOwnProperty(S) && (u = e[S], u != null))
            switch (S) {
              case "children":
              case "dangerouslySetInnerHTML":
                throw Error(s(137, t));
              default:
                zl(l, t, S, u, e, null);
            }
        return;
      default:
        if (Vi(t)) {
          for (A in e)
            e.hasOwnProperty(A) && (u = e[A], u !== void 0 && L0(
              l,
              t,
              A,
              u,
              e,
              void 0
            ));
          return;
        }
    }
    for (c in e)
      e.hasOwnProperty(c) && (u = e[c], u != null && zl(l, t, c, u, e, null));
  }
  var zm = {};
  function Om(l, t, e, u) {
    switch (t) {
      case "div":
      case "span":
      case "svg":
      case "path":
      case "a":
      case "g":
      case "p":
      case "li":
        break;
      case "input":
        var a = null, n = null, f = null, c = null, v = null, S = null, A = null;
        for (T in e) {
          var z = e[T];
          if (e.hasOwnProperty(T) && z != null)
            switch (T) {
              case "checked":
                break;
              case "value":
                break;
              case "defaultValue":
                v = z;
              default:
                u.hasOwnProperty(T) || zl(l, t, T, null, u, z);
            }
        }
        for (var g in u) {
          var T = u[g];
          if (z = e[g], u.hasOwnProperty(g) && (T != null || z != null))
            switch (g) {
              case "type":
                T !== z && (sl = !0), n = T;
                break;
              case "name":
                T !== z && (sl = !0), a = T;
                break;
              case "checked":
                T !== z && (sl = !0), S = T;
                break;
              case "defaultChecked":
                T !== z && (sl = !0), A = T;
                break;
              case "value":
                T !== z && (sl = !0), f = T;
                break;
              case "defaultValue":
                T !== z && (sl = !0), c = T;
                break;
              case "children":
              case "dangerouslySetInnerHTML":
                if (T != null)
                  throw Error(s(137, t));
                break;
              default:
                T !== z && zl(
                  l,
                  t,
                  g,
                  T,
                  u,
                  z
                );
            }
        }
        Li(
          l,
          f,
          c,
          v,
          S,
          A,
          n,
          a
        );
        return;
      case "select":
        T = f = c = g = null;
        for (n in e)
          if (v = e[n], e.hasOwnProperty(n) && v != null)
            switch (n) {
              case "value":
                break;
              case "multiple":
                T = v;
              default:
                u.hasOwnProperty(n) || zl(
                  l,
                  t,
                  n,
                  null,
                  u,
                  v
                );
            }
        for (a in u)
          if (n = u[a], v = e[a], u.hasOwnProperty(a) && (n != null || v != null))
            switch (a) {
              case "value":
                n !== v && (sl = !0), g = n;
                break;
              case "defaultValue":
                n !== v && (sl = !0), c = n;
                break;
              case "multiple":
                n !== v && (sl = !0), f = n;
              default:
                n !== v && zl(
                  l,
                  t,
                  a,
                  n,
                  u,
                  v
                );
            }
        t = c, e = f, u = T, g != null ? Na(l, !!e, g, !1) : !!u != !!e && (t != null ? Na(l, !!e, t, !0) : Na(l, !!e, e ? [] : "", !1));
        return;
      case "textarea":
        T = g = null;
        for (c in e)
          if (a = e[c], e.hasOwnProperty(c) && a != null && !u.hasOwnProperty(c))
            switch (c) {
              case "value":
                break;
              case "children":
                break;
              default:
                zl(l, t, c, null, u, a);
            }
        for (f in u)
          if (a = u[f], n = e[f], u.hasOwnProperty(f) && (a != null || n != null))
            switch (f) {
              case "value":
                a !== n && (sl = !0), g = a;
                break;
              case "defaultValue":
                a !== n && (sl = !0), T = a;
                break;
              case "children":
                break;
              case "dangerouslySetInnerHTML":
                if (a != null) throw Error(s(91));
                break;
              default:
                a !== n && zl(l, t, f, a, u, n);
            }
        _o(l, g, T);
        return;
      case "option":
        for (var R in e)
          if (g = e[R], e.hasOwnProperty(R) && g != null && !u.hasOwnProperty(R))
            switch (R) {
              case "selected":
                l.selected = !1;
                break;
              default:
                zl(
                  l,
                  t,
                  R,
                  null,
                  u,
                  g
                );
            }
        for (v in u)
          if (g = u[v], T = e[v], u.hasOwnProperty(v) && g !== T && (g != null || T != null))
            switch (v) {
              case "selected":
                g !== T && (sl = !0), l.selected = g && typeof g != "function" && typeof g != "symbol";
                break;
              default:
                zl(
                  l,
                  t,
                  v,
                  g,
                  u,
                  T
                );
            }
        return;
      case "img":
      case "link":
      case "area":
      case "base":
      case "br":
      case "col":
      case "embed":
      case "hr":
      case "keygen":
      case "meta":
      case "param":
      case "source":
      case "track":
      case "wbr":
      case "menuitem":
        for (var Y in e)
          g = e[Y], e.hasOwnProperty(Y) && g != null && !u.hasOwnProperty(Y) && zl(l, t, Y, null, u, g);
        for (S in u)
          if (g = u[S], T = e[S], u.hasOwnProperty(S) && g !== T && (g != null || T != null))
            switch (S) {
              case "children":
              case "dangerouslySetInnerHTML":
                if (g != null)
                  throw Error(s(137, t));
                break;
              default:
                zl(
                  l,
                  t,
                  S,
                  g,
                  u,
                  T
                );
            }
        return;
      default:
        if (Vi(t)) {
          for (var el in e)
            g = e[el], e.hasOwnProperty(el) && g !== void 0 && !u.hasOwnProperty(el) && L0(
              l,
              t,
              el,
              void 0,
              u,
              g
            );
          for (A in u)
            g = u[A], T = e[A], !u.hasOwnProperty(A) || g === T || g === void 0 && T === void 0 || L0(
              l,
              t,
              A,
              g,
              u,
              T
            );
          return;
        }
    }
    for (var h in e)
      g = e[h], e.hasOwnProperty(h) && g != null && !u.hasOwnProperty(h) && zl(l, t, h, null, u, g);
    for (z in u)
      g = u[z], T = e[z], !u.hasOwnProperty(z) || g === T || g == null && T == null || zl(l, t, z, g, u, T);
  }
  function Hv(l) {
    switch (l) {
      case "css":
      case "script":
      case "font":
      case "img":
      case "image":
      case "input":
      case "link":
        return !0;
      default:
        return !1;
    }
  }
  function Mm() {
    if (typeof performance.getEntriesByType == "function") {
      for (var l = 0, t = 0, e = performance.getEntriesByType("resource"), u = 0; u < e.length; u++) {
        var a = e[u], n = a.transferSize, f = a.initiatorType, c = a.duration;
        if (n && c && Hv(f)) {
          for (f = 0, c = a.responseEnd, u += 1; u < e.length; u++) {
            var v = e[u], S = v.startTime;
            if (S > c) break;
            var A = v.transferSize, z = v.initiatorType;
            A && Hv(z) && (v = v.responseEnd, f += A * (v < c ? 1 : (c - S) / (v - S)));
          }
          if (--u, t += 8 * (n + f) / (a.duration / 1e3), l++, 10 < l) break;
        }
      }
      if (0 < l) return t / l / 1e6;
    }
    return navigator.connection && (l = navigator.connection.downlink, typeof l == "number") ? l : 5;
  }
  var Q0 = null, V0 = null;
  function tf(l) {
    return l.nodeType === 9 ? l : l.ownerDocument;
  }
  function pv(l) {
    switch (l) {
      case "http://www.w3.org/2000/svg":
        return 1;
      case "http://www.w3.org/1998/Math/MathML":
        return 2;
      default:
        return 0;
    }
  }
  function Bv(l, t) {
    if (l === 0)
      switch (t) {
        case "svg":
          return 1;
        case "math":
          return 2;
        default:
          return 0;
      }
    return l === 1 && t === "foreignObject" ? 0 : l;
  }
  function xv(l, t, e, u) {
    return e = tf(
      e
    ).createElement(l), e[ml] = u, e[El] = t, Dt(e, l, t), ct(e), e;
  }
  function Z0(l, t) {
    return l === "textarea" || l === "noscript" || typeof t.children == "string" || typeof t.children == "number" || typeof t.children == "bigint" || typeof t.dangerouslySetInnerHTML == "object" && t.dangerouslySetInnerHTML !== null && t.dangerouslySetInnerHTML.__html != null;
  }
  var K0 = null;
  function Dm() {
    var l = window.event;
    return l && l.type === "popstate" ? l === K0 ? !1 : (K0 = l, !0) : (K0 = null, !1);
  }
  var J0 = typeof setTimeout == "function" ? setTimeout : void 0, Rm = typeof clearTimeout == "function" ? clearTimeout : void 0, Yv = typeof Promise == "function" ? Promise : void 0, qv = typeof requestAnimationFrame == "function" ? requestAnimationFrame : J0, Nm = typeof queueMicrotask == "function" ? queueMicrotask : typeof Yv < "u" ? function(l) {
    return Yv.resolve(null).then(l).catch(Cm);
  } : J0;
  function Cm(l) {
    setTimeout(function() {
      throw l;
    });
  }
  function Lu(l) {
    return l === "head";
  }
  function Gv(l, t) {
    var e = t, u = 0;
    do {
      var a = e.nextSibling;
      if (l.removeChild(e), a && a.nodeType === 8)
        if (e = a.data, e === "/$" || e === "/&") {
          if (u === 0) {
            l.removeChild(a), mn(t);
            return;
          }
          u--;
        } else if (e === "$" || e === "$?" || e === "$~" || e === "$!" || e === "&")
          u++;
        else if (e === "html")
          lo(
            l.ownerDocument.documentElement
          );
        else if (e === "head") {
          e = l.ownerDocument.head, lo(e);
          for (var n = e.firstChild; n; ) {
            var f = n.nextSibling, c = n.nodeName;
            n[xe] || c === "SCRIPT" || c === "STYLE" || c === "LINK" && n.rel.toLowerCase() === "stylesheet" || e.removeChild(n), n = f;
          }
        } else
          e === "body" && lo(l.ownerDocument.body);
      e = a;
    } while (e);
    mn(t);
  }
  function Xv(l, t) {
    var e = l;
    l = 0;
    do {
      var u = e.nextSibling;
      if (e.nodeType === 1 ? t ? (e._stashedDisplay = e.style.display, e.style.display = "none") : (e.style.display = e._stashedDisplay || "", e.getAttribute("style") === "" && e.removeAttribute("style")) : e.nodeType === 3 && (t ? (e._stashedText = e.nodeValue, e.nodeValue = "") : e.nodeValue = e._stashedText || ""), u && u.nodeType === 8)
        if (e = u.data, e === "/$") {
          if (l === 0) break;
          l--;
        } else
          e !== "$" && e !== "$?" && e !== "$~" && e !== "$!" || l++;
      e = u;
    } while (e);
  }
  function jv(l, t, e) {
    if (t = CSS.escape(t) !== t ? "r-" + btoa(t).replace(/=/g, "") : t, l.style.viewTransitionName = t, e != null && (l.style.viewTransitionClass = e), e = getComputedStyle(l), e.display === "inline") {
      if (t = l.getClientRects(), t.length === 1) var u = 1;
      else
        for (var a = u = 0; a < t.length; a++) {
          var n = t[a];
          0 < n.width && 0 < n.height && u++;
        }
      u === 1 && (l = l.style, l.display = t.length === 1 ? "inline-block" : "block", l.marginTop = "-" + e.paddingTop, l.marginBottom = "-" + e.paddingBottom);
    }
  }
  function Lv(l, t) {
    l = l.style, t = t.style;
    var e = t != null ? t.hasOwnProperty("viewTransitionName") ? t.viewTransitionName : t.hasOwnProperty("view-transition-name") ? t["view-transition-name"] : null : null;
    l.viewTransitionName = e == null || typeof e == "boolean" ? "" : ("" + e).trim(), e = t != null ? t.hasOwnProperty("viewTransitionClass") ? t.viewTransitionClass : t.hasOwnProperty("view-transition-class") ? t["view-transition-class"] : null : null, l.viewTransitionClass = e == null || typeof e == "boolean" ? "" : ("" + e).trim(), l.display === "inline-block" && (t == null ? l.display = l.margin = "" : (e = t.display, l.display = e == null || typeof e == "boolean" ? "" : e, e = t.margin, e != null ? l.margin = e : (e = t.hasOwnProperty("marginTop") ? t.marginTop : t["margin-top"], l.marginTop = e == null || typeof e == "boolean" ? "" : e, t = t.hasOwnProperty("marginBottom") ? t.marginBottom : t["margin-bottom"], l.marginBottom = t == null || typeof t == "boolean" ? "" : t)));
  }
  function Um(l, t, e) {
    return e = e.ownerDocument.defaultView, {
      rect: l,
      abs: t.position === "absolute" || t.position === "fixed",
      clip: t.clipPath !== "none" || t.overflow !== "visible" || t.filter !== "none" || t.mask !== "none" || t.mask !== "none" || t.borderRadius !== "0px",
      view: 0 <= l.bottom && 0 <= l.right && l.top <= e.innerHeight && l.left <= e.innerWidth
    };
  }
  function F0(l) {
    var t = l.getBoundingClientRect(), e = getComputedStyle(l);
    return Um(t, e, l);
  }
  function Hm(l) {
    return l.documentElement.clientHeight;
  }
  function pm(l) {
    this.addEventListener("load", l), this.addEventListener("error", l);
  }
  function Bm(l, t, e, u, a, n, f, c, v) {
    var S = t.nodeType === 9 ? t : t.ownerDocument;
    try {
      var A = S.startViewTransition({
        update: function() {
          var g = S.defaultView, T = g.navigation && g.navigation.transition, R = S.fonts.status;
          u();
          var Y = [];
          if (R === "loaded" && (Hm(S), S.fonts.status === "loading" && Y.push(S.fonts.ready)), R = Y.length, l !== null)
            for (var el = l.suspenseyImages, h = 0, m = 0; m < el.length; m++) {
              var E = el[m];
              if (!E.complete) {
                var _ = E.getBoundingClientRect();
                if (0 < _.bottom && 0 < _.right && _.top < g.innerHeight && _.left < g.innerWidth) {
                  if (h += c1(E), h > Ni) {
                    Y.length = R;
                    break;
                  }
                  E = new Promise(
                    pm.bind(E)
                  ), Y.push(E);
                }
              }
            }
          if (0 < Y.length)
            return g = Promise.race([
              Promise.all(Y),
              new Promise(function(B) {
                return setTimeout(B, 500);
              })
            ]).then(a, a), (T ? Promise.allSettled([T.finished, g]) : g).then(n, n);
          if (a(), T)
            return T.finished.then(
              n,
              n
            );
          n();
        },
        types: e
      });
      S.__reactViewTransition = A;
      var z = [];
      return A.ready.then(
        function() {
          for (var g = S.documentElement.getAnimations({
            subtree: !0
          }), T = 0; T < g.length; T++) {
            var R = g[T], Y = R.effect, el = Y.pseudoElement;
            if (el != null && el.startsWith("::view-transition")) {
              z.push(R), R = Y.getKeyframes();
              for (var h = el = void 0, m = !0, E = 0; E < R.length; E++) {
                var _ = R[E], B = _.width;
                if (el === void 0) el = B;
                else if (el !== B) {
                  m = !1;
                  break;
                }
                if (B = _.height, h === void 0) h = B;
                else if (h !== B) {
                  m = !1;
                  break;
                }
                delete _.width, delete _.height, _.transform === "none" && delete _.transform;
              }
              m && el !== void 0 && h !== void 0 && (Y.setKeyframes(R), m = getComputedStyle(
                Y.target,
                Y.pseudoElement
              ), m.width !== el || m.height !== h) && (m = R[0], m.width = el, m.height = h, m = R[R.length - 1], m.width = el, m.height = h, Y.setKeyframes(R));
            }
          }
          f();
        },
        function(g) {
          S.__reactViewTransition === A && (S.__reactViewTransition = null);
          try {
            if (typeof g == "object" && g !== null)
              switch (g.name) {
                case "InvalidStateError":
                  (g.message === "View transition was skipped because document visibility state is hidden." || g.message === "Skipping view transition because document visibility state has become hidden." || g.message === "Skipping view transition because viewport size changed." || g.message === "Transition was aborted because of invalid state") && (g = null);
              }
            g !== null && v(g);
          } finally {
            u(), a(), f();
          }
        }
      ), A.finished.finally(function() {
        for (var g = 0; g < z.length; g++)
          z[g].cancel();
        S.__reactViewTransition === A && (S.__reactViewTransition = null), c();
      }), A;
    } catch {
      return u(), a(), f(), null;
    }
  }
  function Aa(l, t) {
    this._scope = document.documentElement, this._selector = "::view-transition-" + l + "(" + t + ")";
  }
  Aa.prototype.animate = function(l, t) {
    return t = typeof t == "number" ? { duration: t } : P({}, t), t.pseudoElement = this._selector, this._scope.animate(l, t);
  }, Aa.prototype.getAnimations = function() {
    for (var l = this._scope, t = this._selector, e = l.getAnimations({ subtree: !0 }), u = [], a = 0; a < e.length; a++) {
      var n = e[a].effect;
      n !== null && n.target === l && n.pseudoElement === t && u.push(e[a]);
    }
    return u;
  }, Aa.prototype.getComputedStyle = function() {
    return getComputedStyle(this._scope, this._selector);
  };
  function Qv(l) {
    return {
      name: l,
      group: new Aa("group", l),
      imagePair: new Aa("image-pair", l),
      old: new Aa("old", l),
      new: new Aa("new", l)
    };
  }
  function fe(l) {
    this._fragmentFiber = l, this._observers = this._eventListeners = null;
  }
  fe.prototype.addEventListener = function(l, t, e) {
    var u = null, a = null;
    if (!(e != null && typeof e != "boolean" && (u = e.signal || null, u !== null && u.aborted))) {
      this._eventListeners === null && (this._eventListeners = []);
      var n = this._eventListeners;
      if (Zv(n, l, t, e) === -1) {
        var f = this, c = t;
        e != null && typeof e != "boolean" && e.once === !0 && (c = function(v) {
          f.removeEventListener(
            l,
            t,
            e
          ), typeof t == "function" ? t.call(this, v) : t.handleEvent(v);
        }), u !== null && (a = f.removeEventListener.bind(
          f,
          l,
          t,
          e
        ), u.addEventListener("abort", a, { once: !0 }), a = u.removeEventListener.bind(u, "abort", a)), u = cn(e), n.push({
          type: l,
          listener: t,
          optionsOrUseCapture: e,
          attachedListener: c,
          cleanup: a
        }), b(
          this._fragmentFiber.child,
          !1,
          xm,
          l,
          c,
          u
        );
      }
      this._eventListeners = n;
    }
  };
  function xm(l, t, e, u) {
    return cl(l).addEventListener(
      t,
      e,
      u
    ), !1;
  }
  fe.prototype.removeEventListener = function(l, t, e) {
    var u = this._eventListeners;
    if (u !== null && (t = Zv(
      u,
      l,
      t,
      e
    ), t !== -1)) {
      var a = u[t];
      e = a.attachedListener;
      var n = a.cleanup;
      a = cn(a.optionsOrUseCapture), b(
        this._fragmentFiber.child,
        !1,
        Ym,
        l,
        e,
        a
      ), u.splice(t, 1), n !== null && n();
    }
  };
  function Ym(l, t, e, u) {
    return cl(l).removeEventListener(
      t,
      e,
      u
    ), !1;
  }
  function cn(l) {
    return l != null && typeof l != "boolean" && (l.once === !0 || l.signal instanceof AbortSignal) ? { capture: l.capture, passive: l.passive } : l;
  }
  function Vv(l) {
    return l == null ? "c=0" : typeof l == "boolean" ? "c=" + (l ? "1" : "0") : "c=" + (l.capture ? "1" : "0");
  }
  function Zv(l, t, e, u) {
    if (l.length === 0) return -1;
    u = Vv(u);
    for (var a = 0; a < l.length; a++) {
      var n = l[a];
      if (n.type === t && n.listener === e && Vv(n.optionsOrUseCapture) === u)
        return a;
    }
    return -1;
  }
  fe.prototype.dispatchEvent = function(l) {
    var t = H(
      this._fragmentFiber
    );
    if (t === null) return !0;
    t = cl(t);
    var e = this._eventListeners;
    if (e !== null && 0 < e.length || !l.bubbles) {
      var u = t.nodeType === 9 ? t.createComment("") : document.createTextNode("");
      if (e)
        for (var a = 0; a < e.length; a++) {
          var n = e[a];
          u.addEventListener(
            n.type,
            n.attachedListener,
            cn(n.optionsOrUseCapture)
          );
        }
      if (t.appendChild(u), l = u.dispatchEvent(l), e)
        for (a = 0; a < e.length; a++)
          n = e[a], u.removeEventListener(
            n.type,
            n.attachedListener,
            cn(n.optionsOrUseCapture)
          );
      return t.removeChild(u), l;
    }
    return t.dispatchEvent(l);
  }, fe.prototype.focus = function(l) {
    b(
      this._fragmentFiber.child,
      !0,
      Kv,
      l,
      void 0,
      void 0
    );
  };
  function Kv(l, t) {
    return l.tag === 6 ? !1 : (l = cl(l), wm(l, t));
  }
  fe.prototype.focusLast = function(l) {
    var t = [];
    b(
      this._fragmentFiber.child,
      !0,
      w0,
      t,
      void 0,
      void 0
    );
    for (var e = t.length - 1; 0 <= e && !Kv(t[e], l); e--) ;
  };
  function w0(l, t) {
    return t.push(l), !1;
  }
  fe.prototype.blur = function() {
    var l = H(
      this._fragmentFiber
    );
    l !== null && (l = cl(l), l = tf(l).activeElement, l !== null && b(
      this._fragmentFiber.child,
      !1,
      qm,
      l,
      void 0,
      void 0
    ));
  };
  function qm(l, t) {
    return l.tag === 6 ? !1 : (l = cl(l), l === t || l.contains(t) ? (t.blur(), !0) : !1);
  }
  fe.prototype.observeUsing = function(l) {
    this._observers === null && (this._observers = /* @__PURE__ */ new Set()), this._observers.add(l), b(
      this._fragmentFiber.child,
      !1,
      Gm,
      l,
      void 0,
      void 0
    );
  };
  function Gm(l, t) {
    return l.tag === 6 || (l = cl(l), t.observe(l)), !1;
  }
  fe.prototype.unobserveUsing = function(l) {
    var t = this._observers;
    if (t !== null && t.has(l)) {
      t.delete(l), b(
        this._fragmentFiber.child,
        !1,
        Xm,
        l,
        void 0,
        void 0
      );
      for (var e = t = 0; e < Ne.length; e++) {
        var u = Ne[e];
        u.fragmentInstance === this && u.observer === l ? l.unobserve(u.instance) : Ne[t++] = u;
      }
      Ne.length = t;
    }
  };
  function Xm(l, t) {
    return l.tag === 6 || (l = cl(l), t.unobserve(l)), !1;
  }
  var Ne = [], W0 = !1;
  function jm(l, t, e) {
    Ne.push({
      fragmentInstance: l,
      observer: t,
      instance: e
    }), W0 || (W0 = !0, Wm(function() {
      W0 = !1;
      var u = Ne;
      Ne = [];
      for (var a = 0; a < u.length; a++) {
        var n = u[a];
        n.observer.unobserve(n.instance);
      }
    }));
  }
  fe.prototype.getClientRects = function() {
    var l = [];
    return b(
      this._fragmentFiber.child,
      !1,
      Lm,
      l,
      void 0,
      void 0
    ), l;
  };
  function Lm(l, t) {
    if (l.tag === 6) {
      l = l.stateNode;
      var e = l.ownerDocument.createRange();
      e.selectNodeContents(l), t.push.apply(t, e.getClientRects());
    } else
      l = cl(l), t.push.apply(t, l.getClientRects());
    return !1;
  }
  fe.prototype.getRootNode = function(l) {
    var t = H(
      this._fragmentFiber
    );
    return t === null ? this : cl(t).getRootNode(l);
  }, fe.prototype.compareDocumentPosition = function(l) {
    var t = H(
      this._fragmentFiber
    );
    if (t === null) return Node.DOCUMENT_POSITION_DISCONNECTED;
    var e = [];
    b(
      this._fragmentFiber.child,
      !1,
      w0,
      e,
      void 0,
      void 0
    );
    var u = cl(t);
    if (e.length === 0) {
      if (e = u, ul(this._fragmentFiber)) {
        l: {
          for (t = this._fragmentFiber.return; t !== null; ) {
            if (t.tag === 4) {
              t = t.stateNode.containerInfo;
              break l;
            }
            if (t.tag === 3 || t.tag === 5 || t.tag === 27)
              break;
            t = t.return;
          }
          t = null;
        }
        t != null && (e = t);
      }
      t = this._fragmentFiber;
      var a = u = e.compareDocumentPosition(l);
      return e === l ? a = Node.DOCUMENT_POSITION_CONTAINS : u & Node.DOCUMENT_POSITION_CONTAINED_BY && (e = Yl(t)[1], e === null ? a = Node.DOCUMENT_POSITION_PRECEDING : (l = cl(e).compareDocumentPosition(
        l
      ), a = l === 0 || l & Node.DOCUMENT_POSITION_FOLLOWING ? Node.DOCUMENT_POSITION_FOLLOWING : Node.DOCUMENT_POSITION_PRECEDING)), a |= Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC;
    }
    t = cl(e[0]), a = cl(e[e.length - 1]);
    var n = ul(this._fragmentFiber) ? t.parentElement : u;
    if (n == null)
      return Node.DOCUMENT_POSITION_DISCONNECTED;
    u = n.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_CONTAINED_BY, n = n.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_CONTAINED_BY;
    var f = t.compareDocumentPosition(l), c = a.compareDocumentPosition(l), v = f & Node.DOCUMENT_POSITION_CONTAINED_BY || c & Node.DOCUMENT_POSITION_CONTAINED_BY;
    return c = u && n && f & Node.DOCUMENT_POSITION_FOLLOWING && c & Node.DOCUMENT_POSITION_PRECEDING, t = u && t === l || n && a === l || v || c ? Node.DOCUMENT_POSITION_CONTAINED_BY : !u && t === l || !n && a === l ? Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC : f, t & Node.DOCUMENT_POSITION_DISCONNECTED || t & Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC || Qm(
      t,
      this._fragmentFiber,
      e[0],
      e[e.length - 1],
      l
    ) ? t : Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC;
  };
  function Qm(l, t, e, u, a) {
    var n = ke(a);
    if (l & Node.DOCUMENT_POSITION_CONTAINED_BY) {
      if (e = !!n)
        l: {
          for (; n !== null; ) {
            if (n.tag === 7 && (n === t || n.alternate === t)) {
              e = !0;
              break l;
            }
            n = n.return;
          }
          e = !1;
        }
      return e;
    }
    if (l & Node.DOCUMENT_POSITION_CONTAINS) {
      if (n === null)
        return n = a.ownerDocument, a === n || a === n.documentElement || a === n.body;
      l: {
        for (n = t, t = H(t); n !== null; ) {
          if (!(n.tag !== 5 && n.tag !== 3 && n.tag !== 27 || n !== t && n.alternate !== t)) {
            n = !0;
            break l;
          }
          n = n.return;
        }
        n = !1;
      }
      return n;
    }
    return l & Node.DOCUMENT_POSITION_PRECEDING ? ((t = !!n) && !(t = n === e) && (t = at(
      e,
      n,
      pt
    ), t === null ? t = !1 : (b(
      t,
      !0,
      $t,
      n,
      e
    ), n = kl, kl = null, t = n !== null)), t) : l & Node.DOCUMENT_POSITION_FOLLOWING ? ((t = !!n) && !(t = n === u) && (t = at(
      u,
      n,
      pt
    ), t === null ? t = !1 : (b(
      t,
      !0,
      Nt,
      n,
      u
    ), n = kl, Vl = kl = null, t = n !== null)), t) : !1;
  }
  function Jv(l, t) {
    var e = l.ownerDocument.createRange();
    e.selectNodeContents(l), l = e.getBoundingClientRect(), window.scrollTo(
      window.scrollX + l.left,
      t ? window.scrollY + l.top : window.scrollY + l.bottom - window.innerHeight
    );
  }
  fe.prototype.scrollIntoView = function(l) {
    if (typeof l == "object") throw Error(s(566));
    var t = [];
    b(
      this._fragmentFiber.child,
      !1,
      w0,
      t,
      void 0,
      void 0
    );
    var e = l !== !1;
    if (t.length === 0) {
      var u = Yl(
        this._fragmentFiber
      );
      if (u = e ? u[1] || u[0] || H(this._fragmentFiber) : u[0] || u[1], u === null) return;
      if (u.tag === 6) {
        l = cl(u), Jv(l, e);
        return;
      }
      if (u = cl(u), u.nodeType !== 9) {
        if (u.nodeType === 11) {
          e = "host" in u ? u.host : null, e !== null && e.scrollIntoView(l);
          return;
        }
        u.scrollIntoView(l);
      }
    }
    for (u = e ? t.length - 1 : 0; u !== (e ? -1 : t.length); ) {
      var a = t[u];
      a.tag === 6 ? (a = cl(a), Jv(a, e)) : cl(a).scrollIntoView(l), u += e ? -1 : 1;
    }
  };
  function Vm(l, t) {
    return l = cl(l), Fv(l, t), !1;
  }
  function Fv(l, t) {
    l.reactFragments == null && (l.reactFragments = /* @__PURE__ */ new Set()), l.reactFragments.add(t);
  }
  function wv(l, t) {
    var e = t._eventListeners;
    if (e !== null)
      for (var u = 0; u < e.length; u++) {
        var a = e[u];
        l.addEventListener(
          a.type,
          a.attachedListener,
          cn(a.optionsOrUseCapture)
        );
      }
    l.nodeType !== 3 && (e = t._observers, e !== null && e.forEach(function(n) {
      for (var f = 0, c = 0; c < Ne.length; c++) {
        var v = Ne[c];
        (v.fragmentInstance !== t || v.observer !== n || v.instance !== l) && (Ne[f++] = v);
      }
      Ne.length = f, n.observe(l);
    }), Fv(l, t));
  }
  function Zm(l, t) {
    var e = t._eventListeners;
    if (e !== null)
      for (var u = 0; u < e.length; u++) {
        var a = e[u];
        l.removeEventListener(
          a.type,
          a.attachedListener,
          cn(a.optionsOrUseCapture)
        );
      }
    l.nodeType !== 3 && (e = t._observers, e !== null && e.forEach(function(n) {
      typeof n.rootMargin == "string" ? jm(
        t,
        n,
        l
      ) : n.unobserve(l);
    }), l.reactFragments != null && l.reactFragments.delete(t));
  }
  function $0(l) {
    var t = l.firstChild;
    for (t && t.nodeType === 10 && (t = t.nextSibling); t; ) {
      var e = t;
      switch (t = t.nextSibling, e.nodeName) {
        case "HTML":
        case "HEAD":
        case "BODY":
          $0(e), _e(e);
          continue;
        case "SCRIPT":
        case "STYLE":
          continue;
        case "LINK":
          if (e.rel.toLowerCase() === "stylesheet") continue;
      }
      l.removeChild(e);
    }
  }
  function Km(l, t, e, u) {
    for (; l.nodeType === 1; ) {
      var a = e;
      if (l.nodeName.toLowerCase() !== t.toLowerCase()) {
        if (!u && (l.nodeName !== "INPUT" || l.type !== "hidden"))
          break;
      } else if (u) {
        if (!l[xe])
          switch (t) {
            case "meta":
              if (!l.hasAttribute("itemprop")) break;
              return l;
            case "link":
              if (n = l.getAttribute("rel"), n === "stylesheet" && l.hasAttribute("data-precedence"))
                break;
              if (n !== a.rel || l.getAttribute("href") !== (a.href == null || a.href === "" ? null : a.href) || l.getAttribute("crossorigin") !== (a.crossOrigin == null ? null : a.crossOrigin) || l.getAttribute("title") !== (a.title == null ? null : a.title))
                break;
              return l;
            case "style":
              if (l.hasAttribute("data-precedence")) break;
              return l;
            case "script":
              if (n = l.getAttribute("src"), (n !== (a.src == null ? null : a.src) || l.getAttribute("type") !== (a.type == null ? null : a.type) || l.getAttribute("crossorigin") !== (a.crossOrigin == null ? null : a.crossOrigin)) && n && l.hasAttribute("async") && !l.hasAttribute("itemprop"))
                break;
              return l;
            default:
              return l;
          }
      } else if (t === "input" && l.type === "hidden") {
        var n = a.name == null ? null : "" + a.name;
        if (a.type === "hidden" && l.getAttribute("name") === n)
          return l;
      } else return l;
      if (l = he(l.nextSibling), l === null) break;
    }
    return null;
  }
  function Jm(l, t, e) {
    if (t === "") return null;
    for (; l.nodeType !== 3; )
      if ((l.nodeType !== 1 || l.nodeName !== "INPUT" || l.type !== "hidden") && !e || (l = he(l.nextSibling), l === null)) return null;
    return l;
  }
  function Wv(l, t) {
    for (; l.nodeType !== 8; )
      if ((l.nodeType !== 1 || l.nodeName !== "INPUT" || l.type !== "hidden") && !t || (l = he(l.nextSibling), l === null)) return null;
    return l;
  }
  function I0(l) {
    return l.data === "$?" || l.data === "$~";
  }
  function k0(l) {
    return l.data === "$!" || l.data === "$?" && l.ownerDocument.readyState !== "loading";
  }
  function Fm(l, t) {
    var e = l.ownerDocument;
    if (l.data === "$~") l._reactRetry = t;
    else if (l.data !== "$?" || e.readyState !== "loading")
      t();
    else {
      var u = function() {
        t(), e.removeEventListener("DOMContentLoaded", u);
      };
      e.addEventListener("DOMContentLoaded", u), l._reactRetry = u;
    }
  }
  function he(l) {
    for (; l != null; l = l.nextSibling) {
      var t = l.nodeType;
      if (t === 1 || t === 3) break;
      if (t === 8) {
        if (t = l.data, t === "$" || t === "$!" || t === "$?" || t === "$~" || t === "&" || t === "F!" || t === "F")
          break;
        if (t === "/$" || t === "/&") return null;
      }
    }
    return l;
  }
  var P0 = null;
  function $v(l) {
    l = l.nextSibling;
    for (var t = 0; l; ) {
      if (l.nodeType === 8) {
        var e = l.data;
        if (e === "/$" || e === "/&") {
          if (t === 0)
            return he(l.nextSibling);
          t--;
        } else
          e !== "$" && e !== "$!" && e !== "$?" && e !== "$~" && e !== "&" || t++;
      }
      l = l.nextSibling;
    }
    return null;
  }
  function Iv(l) {
    l = l.previousSibling;
    for (var t = 0; l; ) {
      if (l.nodeType === 8) {
        var e = l.data;
        if (e === "$" || e === "$!" || e === "$?" || e === "$~" || e === "&") {
          if (t === 0) return l;
          t--;
        } else e !== "/$" && e !== "/&" || t++;
      }
      l = l.previousSibling;
    }
    return null;
  }
  function wm(l, t) {
    function e() {
      u = !0;
    }
    if (l.ownerDocument.activeElement === l) return !0;
    var u = !1;
    try {
      l.ownerDocument.addEventListener("focus", e, !0), (l.focus || HTMLElement.prototype.focus).call(l, t);
    } finally {
      l.ownerDocument.removeEventListener("focus", e, !0);
    }
    return u;
  }
  function Wm(l) {
    qv(function() {
      qv(function(t) {
        return l(t);
      });
    });
  }
  function kv(l, t, e) {
    switch (t = tf(e), l) {
      case "html":
        if (l = t.documentElement, !l) throw Error(s(452));
        return l;
      case "head":
        if (l = t.head, !l) throw Error(s(453));
        return l;
      case "body":
        if (l = t.body, !l) throw Error(s(454));
        return l;
      default:
        throw Error(s(451));
    }
  }
  function Pv(l, t, e) {
    for (var u in e) {
      var a = e[u];
      e.hasOwnProperty(u) && a != null && zl(l, t, u, null, zm, a);
    }
    e.dangerouslySetInnerHTML != null && (l.textContent = ""), l.onclick === Ye && (l.onclick = null), _e(l);
  }
  function lo(l) {
    for (var t = l.attributes; t.length; )
      l.removeAttributeNode(t[0]);
    _e(l);
  }
  var Se = /* @__PURE__ */ new Map(), l1 = /* @__PURE__ */ new Set();
  function ef(l) {
    if (typeof l.getRootNode == "function") {
      var t = l.getRootNode();
      if (t.nodeType === 9 || t.nodeType === 11) return t;
    }
    return l.nodeType === 9 ? l : l.ownerDocument;
  }
  var du = J.d;
  J.d = {
    f: $m,
    r: Im,
    D: km,
    C: Pm,
    L: ly,
    m: ty,
    X: uy,
    S: ey,
    M: ay
  };
  function $m() {
    var l = du.f(), t = Ti();
    return l || t;
  }
  function Im(l) {
    var t = Eu(l);
    t !== null && t.tag === 5 && t.type === "form" ? er(t) : du.r(l);
  }
  var on = typeof document > "u" ? null : document;
  function t1(l, t, e) {
    var u = on;
    if (u && typeof t == "string" && t) {
      var a = se(t);
      a = 'link[rel="' + l + '"][href="' + a + '"]', typeof e == "string" && (a += '[crossorigin="' + e + '"]'), l1.has(a) || (l1.add(a), l = { rel: l, crossOrigin: e, href: t }, u.querySelector(a) === null && (t = u.createElement("link"), Dt(t, "link", l), ct(t), u.head.appendChild(t)));
    }
  }
  function km(l) {
    du.D(l), t1("dns-prefetch", l, null);
  }
  function Pm(l, t) {
    du.C(l, t), t1("preconnect", l, t);
  }
  function ly(l, t, e) {
    du.L(l, t, e);
    var u = on;
    if (u && l && t) {
      var a = 'link[rel="preload"][as="' + se(t) + '"]';
      t === "image" && e && e.imageSrcSet ? (a += '[imagesrcset="' + se(
        e.imageSrcSet
      ) + '"]', typeof e.imageSizes == "string" && (a += '[imagesizes="' + se(
        e.imageSizes
      ) + '"]')) : a += '[href="' + se(l) + '"]';
      var n = a;
      switch (t) {
        case "style":
          n = sn(l);
          break;
        case "script":
          n = rn(l);
      }
      if (!(Se.has(n) || (l = P(
        {
          rel: "preload",
          href: t === "image" && e && e.imageSrcSet ? void 0 : l,
          as: t
        },
        e
      ), Se.set(n, l), u.querySelector(a) !== null || t === "style" && u.querySelector(uf(n)) || t === "script" && u.querySelector(af(n))))) {
        var f = u.createElement("link");
        Dt(f, "link", l), t === "style" && (f[be] = !0, f.onload = f.onerror = function() {
          gf(f);
        }), ct(f), u.head.appendChild(f);
      }
    }
  }
  function ty(l, t) {
    du.m(l, t);
    var e = on;
    if (e && l) {
      var u = t && typeof t.as == "string" ? t.as : "script", a = 'link[rel="modulepreload"][as="' + se(u) + '"][href="' + se(l) + '"]', n = a;
      switch (u) {
        case "audioworklet":
        case "paintworklet":
        case "serviceworker":
        case "sharedworker":
        case "worker":
        case "script":
          n = rn(l);
      }
      if (!Se.has(n) && (l = P({ rel: "modulepreload", href: l }, t), Se.set(n, l), e.querySelector(a) === null)) {
        switch (u) {
          case "audioworklet":
          case "paintworklet":
          case "serviceworker":
          case "sharedworker":
          case "worker":
          case "script":
            if (e.querySelector(af(n)))
              return;
        }
        u = e.createElement("link"), Dt(u, "link", l), ct(u), e.head.appendChild(u);
      }
    }
  }
  function ey(l, t, e) {
    du.S(l, t, e);
    var u = on;
    if (u && l) {
      var a = Tu(u).hoistableStyles, n = sn(l);
      t = t || "default";
      var f = a.get(n);
      if (!f) {
        var c = { loading: 0, preload: null };
        if (f = u.querySelector(
          uf(n)
        ))
          c.loading = 5;
        else {
          l = P(
            { rel: "stylesheet", href: l, "data-precedence": t },
            e
          ), (e = Se.get(n)) && to(l, e);
          var v = f = u.createElement("link");
          ct(v), Dt(v, "link", l), v._p = new Promise(function(S, A) {
            v.onload = S, v.onerror = A;
          }), v.addEventListener("load", function() {
            c.loading |= 1;
          }), v.addEventListener("error", function() {
            c.loading |= 2;
          }), c.loading |= 4, Di(f, t, u);
        }
        f = {
          type: "stylesheet",
          instance: f,
          count: 1,
          state: c
        }, a.set(n, f);
      }
    }
  }
  function uy(l, t) {
    du.X(l, t);
    var e = on;
    if (e && l) {
      var u = Tu(e).hoistableScripts, a = rn(l), n = u.get(a);
      n || (n = e.querySelector(af(a)), n || (l = P({ src: l, async: !0 }, t), (t = Se.get(a)) && eo(l, t), n = e.createElement("script"), ct(n), Dt(n, "link", l), e.head.appendChild(n)), n = {
        type: "script",
        instance: n,
        count: 1,
        state: null
      }, u.set(a, n));
    }
  }
  function ay(l, t) {
    du.M(l, t);
    var e = on;
    if (e && l) {
      var u = Tu(e).hoistableScripts, a = rn(l), n = u.get(a);
      n || (n = e.querySelector(af(a)), n || (l = P({ src: l, async: !0, type: "module" }, t), (t = Se.get(a)) && eo(l, t), n = e.createElement("script"), ct(n), Dt(n, "link", l), e.head.appendChild(n)), n = {
        type: "script",
        instance: n,
        count: 1,
        state: null
      }, u.set(a, n));
    }
  }
  function e1(l, t, e, u) {
    var a = (a = Te.current) ? ef(a) : null;
    if (!a) throw Error(s(446));
    switch (l) {
      case "meta":
      case "title":
        return null;
      case "style":
        return typeof e.precedence == "string" && typeof e.href == "string" ? (e = sn(e.href), t = Tu(
          a
        ).hoistableStyles, u = t.get(e), u || (u = {
          type: "style",
          instance: null,
          count: 0,
          state: null
        }, t.set(e, u)), u) : { type: "void", instance: null, count: 0, state: null };
      case "link":
        if (e.rel === "stylesheet" && typeof e.href == "string" && typeof e.precedence == "string") {
          l = sn(e.href);
          var n = Tu(
            a
          ).hoistableStyles, f = n.get(l);
          if (f || (a = a.ownerDocument || a, f = {
            type: "stylesheet",
            instance: null,
            count: 0,
            state: { loading: 0, preload: null }
          }, n.set(l, f), (n = a.querySelector(
            uf(l)
          )) ? n._p || (f.instance = n, f.state.loading = 5) : (n = Se.get(l), n || (n = {
            rel: "preload",
            as: "style",
            href: e.href,
            crossOrigin: e.crossOrigin,
            integrity: e.integrity,
            media: e.media,
            hrefLang: e.hrefLang,
            referrerPolicy: e.referrerPolicy
          }, Se.set(l, n)), ny(
            a,
            l,
            n,
            f.state
          ))), t && u === null)
            throw Error(s(528, ""));
          return f;
        }
        if (t && u !== null)
          throw Error(s(529, ""));
        return null;
      case "script":
        return t = e.async, e = e.src, typeof e == "string" && t && typeof t != "function" && typeof t != "symbol" ? (e = rn(e), t = Tu(
          a
        ).hoistableScripts, u = t.get(e), u || (u = {
          type: "script",
          instance: null,
          count: 0,
          state: null
        }, t.set(e, u)), u) : { type: "void", instance: null, count: 0, state: null };
      default:
        throw Error(s(444, l));
    }
  }
  function sn(l) {
    return 'href="' + se(l) + '"';
  }
  function uf(l) {
    return 'link[rel="stylesheet"][' + l + "]";
  }
  function u1(l) {
    return P({}, l, {
      "data-precedence": l.precedence,
      precedence: null
    });
  }
  function ny(l, t, e, u) {
    if (t = l.querySelector(
      'link[rel="preload"][as="style"][' + t + "]"
    )) {
      if (t[be] !== !0) {
        u.loading = 1;
        return;
      }
    } else
      t = l.createElement("link"), t[be] = !0, t.onload = t.onerror = gf.bind(null, t), Dt(t, "link", e), ct(t), l.head.appendChild(t);
    u.preload = t, t.addEventListener("load", function() {
      return u.loading |= 1;
    }), t.addEventListener("error", function() {
      return u.loading |= 2;
    });
  }
  function rn(l) {
    return '[src="' + se(l) + '"]';
  }
  function af(l) {
    return "script[async]" + l;
  }
  function a1(l, t, e) {
    if (t.count++, t.instance === null)
      switch (t.type) {
        case "style":
          var u = l.querySelector(
            'style[data-href~="' + se(e.href) + '"]'
          );
          if (u)
            return t.instance = u, ct(u), u;
          var a = P({}, e, {
            "data-href": e.href,
            "data-precedence": e.precedence,
            href: null,
            precedence: null
          });
          return u = (l.ownerDocument || l).createElement(
            "style"
          ), ct(u), Dt(u, "style", a), Di(u, e.precedence, l), t.instance = u;
        case "stylesheet":
          a = sn(e.href);
          var n = l.querySelector(
            uf(a)
          );
          if (n)
            return t.state.loading |= 4, t.instance = n, ct(n), n;
          u = u1(e), (a = Se.get(a)) && to(u, a), n = (l.ownerDocument || l).createElement("link"), ct(n);
          var f = n;
          return f._p = new Promise(function(c, v) {
            f.onload = c, f.onerror = v;
          }), Dt(n, "link", u), t.state.loading |= 4, Di(n, e.precedence, l), t.instance = n;
        case "script":
          return n = rn(e.src), (a = l.querySelector(
            af(n)
          )) ? (t.instance = a, ct(a), a) : (u = e, (a = Se.get(n)) && (u = P({}, e), eo(u, a)), l = l.ownerDocument || l, a = l.createElement("script"), ct(a), Dt(a, "link", u), l.head.appendChild(a), t.instance = a);
        case "void":
          return null;
        default:
          throw Error(s(443, t.type));
      }
    else
      t.type === "stylesheet" && (t.state.loading & 4) === 0 && (u = t.instance, t.state.loading |= 4, Di(u, e.precedence, l));
    return t.instance;
  }
  function Di(l, t, e) {
    for (var u = e.querySelectorAll(
      'link[rel="stylesheet"][data-precedence],style[data-precedence]'
    ), a = u.length ? u[u.length - 1] : null, n = a, f = 0; f < u.length; f++) {
      var c = u[f];
      if (c.dataset.precedence === t) n = c;
      else if (n !== a) break;
    }
    n ? n.parentNode.insertBefore(l, n.nextSibling) : (t = e.nodeType === 9 ? e.head : e, t.insertBefore(l, t.firstChild));
  }
  function to(l, t) {
    l.crossOrigin == null && (l.crossOrigin = t.crossOrigin), l.referrerPolicy == null && (l.referrerPolicy = t.referrerPolicy), l.title == null && (l.title = t.title);
  }
  function eo(l, t) {
    l.crossOrigin == null && (l.crossOrigin = t.crossOrigin), l.referrerPolicy == null && (l.referrerPolicy = t.referrerPolicy), l.integrity == null && (l.integrity = t.integrity);
  }
  var Ri = null;
  function n1(l, t, e) {
    if (Ri === null) {
      var u = /* @__PURE__ */ new Map(), a = Ri = /* @__PURE__ */ new Map();
      a.set(e, u);
    } else
      a = Ri, u = a.get(e), u || (u = /* @__PURE__ */ new Map(), a.set(e, u));
    if (u.has(l)) return u;
    for (u.set(l, null), e = e.getElementsByTagName(l), a = 0; a < e.length; a++) {
      var n = e[a];
      if (!(n[xe] || n[ml] || l === "link" && n.getAttribute("rel") === "stylesheet") && n.namespaceURI !== "http://www.w3.org/2000/svg") {
        var f = n.getAttribute(t) || "";
        f = l + f;
        var c = u.get(f);
        c ? c.push(n) : u.set(f, [n]);
      }
    }
    return u;
  }
  function uo(l, t, e) {
    l = l.ownerDocument || l, l.head.insertBefore(
      e,
      t === "title" ? l.querySelector("head > title") : null
    );
  }
  function fy(l, t, e) {
    if (e === 1 || t.itemProp != null) return !1;
    switch (l) {
      case "meta":
      case "title":
        return !0;
      case "style":
        if (typeof t.precedence != "string" || typeof t.href != "string" || t.href === "")
          break;
        return !0;
      case "link":
        if (typeof t.rel != "string" || typeof t.href != "string" || t.href === "" || t.onLoad || t.onError)
          break;
        switch (t.rel) {
          case "stylesheet":
            return l = t.disabled, typeof t.precedence == "string" && l == null;
          default:
            return !0;
        }
      case "script":
        if (t.async && typeof t.async != "function" && typeof t.async != "symbol" && !t.onLoad && !t.onError && t.src && typeof t.src == "string")
          return !0;
    }
    return !1;
  }
  function f1(l, t) {
    return l === "img" && t.src != null && t.src !== "" && t.onLoad == null && t.loading !== "lazy";
  }
  function i1(l) {
    return !(l.type === "stylesheet" && (l.state.loading & 3) === 0);
  }
  function c1(l) {
    return (l.width || 100) * (l.height || 100) * (typeof devicePixelRatio == "number" ? devicePixelRatio : 1) * 0.25;
  }
  function o1(l, t) {
    typeof t.decode == "function" && (l.imgCount++, t.complete || (l.imgBytes += c1(t), l.suspenseyImages.push(t)), l = oy.bind(l), t.decode().then(l, l));
  }
  function iy(l, t, e, u) {
    if (e.type === "stylesheet" && (typeof u.media != "string" || matchMedia(u.media).matches !== !1) && (e.state.loading & 4) === 0) {
      if (e.instance === null) {
        var a = sn(u.href), n = t.querySelector(
          uf(a)
        );
        if (n) {
          t = n._p, t !== null && typeof t == "object" && typeof t.then == "function" && (l.count++, l = nf.bind(l), t.then(l, l)), e.state.loading |= 4, e.instance = n, ct(n);
          return;
        }
        n = t.ownerDocument || t, u = u1(u), (a = Se.get(a)) && to(u, a), n = n.createElement("link"), ct(n);
        var f = n;
        f._p = new Promise(function(c, v) {
          f.onload = c, f.onerror = v;
        }), Dt(n, "link", u), e.instance = n;
      }
      l.stylesheets === null && (l.stylesheets = /* @__PURE__ */ new Map()), l.stylesheets.set(e, t), (t = e.state.preload) && (e.state.loading & 3) === 0 && (l.count++, e = nf.bind(l), t.addEventListener("load", e), t.addEventListener("error", e));
    }
  }
  var Ni = 0;
  function cy(l, t) {
    return l.stylesheets && l.count === 0 && Ui(l, l.stylesheets), 0 < l.count || 0 < l.imgCount ? function(e) {
      var u = setTimeout(function() {
        if (l.stylesheets && Ui(l, l.stylesheets), l.unsuspend) {
          var n = l.unsuspend;
          l.unsuspend = null, n();
        }
      }, 6e4 + t);
      0 < l.imgBytes && Ni === 0 && (Ni = 62500 * Mm());
      var a = setTimeout(
        function() {
          if (l.waitingForImages = !1, l.count === 0 && (l.stylesheets && Ui(l, l.stylesheets), l.unsuspend)) {
            var n = l.unsuspend;
            l.unsuspend = null, n();
          }
        },
        (l.imgBytes > Ni ? 50 : 800) + t
      );
      return l.unsuspend = e, function() {
        l.unsuspend = null, clearTimeout(u), clearTimeout(a);
      };
    } : null;
  }
  function s1(l) {
    if (l.count === 0 && (l.imgCount === 0 || !l.waitingForImages)) {
      if (l.stylesheets) Ui(l, l.stylesheets);
      else if (l.unsuspend) {
        var t = l.unsuspend;
        l.unsuspend = null, t();
      }
    }
  }
  function nf() {
    this.count--, s1(this);
  }
  function oy() {
    this.imgCount--, s1(this);
  }
  var Ci = null;
  function Ui(l, t) {
    l.stylesheets = null, l.unsuspend !== null && (l.count++, Ci = /* @__PURE__ */ new Map(), t.forEach(sy, l), Ci = null, nf.call(l));
  }
  function sy(l, t) {
    if (!(t.state.loading & 4)) {
      var e = Ci.get(l);
      if (e) var u = e.get(null);
      else {
        e = /* @__PURE__ */ new Map(), Ci.set(l, e);
        for (var a = l.querySelectorAll(
          "link[data-precedence],style[data-precedence]"
        ), n = 0; n < a.length; n++) {
          var f = a[n];
          (f.nodeName === "LINK" || f.getAttribute("media") !== "not all") && (e.set(f.dataset.precedence, f), u = f);
        }
        u && e.set(null, u);
      }
      a = t.instance, f = a.getAttribute("data-precedence"), n = e.get(f) || u, n === u && e.set(null, a), e.set(f, a), this.count++, u = nf.bind(this), a.addEventListener("load", u), a.addEventListener("error", u), n ? n.parentNode.insertBefore(a, n.nextSibling) : (l = l.nodeType === 9 ? l.head : l, l.insertBefore(a, l.firstChild)), t.state.loading |= 4;
    }
  }
  var vn = {
    $$typeof: Kl,
    Provider: null,
    Consumer: null,
    _currentValue: It,
    _currentValue2: It,
    _threadCount: 0
  };
  function ry(l, t, e, u, a, n, f, c, v) {
    this.tag = 1, this.containerInfo = l, this.pingCache = this.current = this.pendingChildren = null, this.timeoutHandle = -1, this.callbackNode = this.next = this.pendingContext = this.context = this.cancelPendingCommit = null, this.callbackPriority = 0, this.expirationTimes = yt(-1), this.entangledLanes = this.shellSuspendCounter = this.errorRecoveryDisabledLanes = this.expiredLanes = this.warmLanes = this.pingedLanes = this.suspendedLanes = this.pendingLanes = 0, this.entanglements = yt(0), this.hiddenUpdates = yt(null), this.identifierPrefix = u, this.onUncaughtError = a, this.onCaughtError = n, this.onRecoverableError = f, this.pooledCache = null, this.pooledCacheLanes = 0, this.formState = v, this.transitionTypes = null, this.incompleteTransitions = /* @__PURE__ */ new Map();
  }
  function r1(l, t, e, u, a, n, f, c, v, S, A, z) {
    return l = new ry(
      l,
      t,
      e,
      f,
      v,
      S,
      A,
      z,
      c
    ), t = 1, n === !0 && (t |= 24), n = Zt(3, null, null, t), l.current = n, n.stateNode = l, t = Sc(), t.refCount++, l.pooledCache = t, t.refCount++, n.memoizedState = {
      element: u,
      isDehydrated: e,
      cache: t
    }, bc(n), l;
  }
  function v1(l) {
    return l ? (l = qa, l) : qa;
  }
  function d1(l, t, e, u, a, n) {
    a = v1(a), u.context === null ? u.context = a : u.pendingContext = a, u = Nu(t), u.payload = { element: e }, n = n === void 0 ? null : n, n !== null && (u.callback = n), e = Cu(l, u, t), e !== null && (wt(e, l, t), Yn(e, l, t));
  }
  function m1(l, t) {
    if (l = l.memoizedState, l !== null && l.dehydrated !== null) {
      var e = l.retryLane;
      l.retryLane = e !== 0 && e < t ? e : t;
    }
  }
  function ao(l, t) {
    m1(l, t), (l = l.alternate) && m1(l, t);
  }
  function y1(l) {
    if (l.tag === 13 || l.tag === 31) {
      var t = aa(l, 67108864);
      t !== null && wt(t, l, 67108864), ao(l, 67108864);
    }
  }
  function g1(l) {
    if (l.tag === 13 || l.tag === 31) {
      var t = ne();
      t = Wl(t);
      var e = aa(l, t);
      e !== null && wt(e, l, t), ao(l, t);
    }
  }
  var dn = !0;
  function vy(l, t, e, u) {
    var a = p.T;
    p.T = null;
    var n = J.p;
    try {
      J.p = 2, no(l, t, e, u);
    } finally {
      J.p = n, p.T = a;
    }
  }
  function dy(l, t, e, u) {
    var a = p.T;
    p.T = null;
    var n = J.p;
    try {
      J.p = 8, no(l, t, e, u);
    } finally {
      J.p = n, p.T = a;
    }
  }
  function no(l, t, e, u) {
    if (dn) {
      var a = fo(u);
      if (a === null)
        j0(
          l,
          t,
          u,
          Hi,
          e
        ), S1(l, u);
      else if (yy(
        a,
        l,
        t,
        e,
        u
      ))
        u.stopPropagation();
      else if (S1(l, u), t & 4 && -1 < my.indexOf(l)) {
        for (; a !== null; ) {
          var n = Eu(a);
          if (n !== null)
            switch (n.tag) {
              case 3:
                if (n = n.stateNode, n.current.memoizedState.isDehydrated) {
                  var f = nl(n.pendingLanes);
                  if (f !== 0) {
                    var c = n;
                    for (c.pendingLanes |= 2, c.entangledLanes |= 2; f; ) {
                      var v = 1 << 31 - I(f);
                      c.entanglements[1] |= v, f &= ~v;
                    }
                    Je(n), (Tl & 6) === 0 && (hi = Ct() + 500, kn(0));
                  }
                }
                break;
              case 31:
              case 13:
                c = aa(n, 2), c !== null && wt(c, n, 2), Ti(), ao(n, 2);
            }
          if (n = fo(u), n === null && j0(
            l,
            t,
            u,
            Hi,
            e
          ), n === a) break;
          a = n;
        }
        a !== null && u.stopPropagation();
      } else
        j0(
          l,
          t,
          u,
          null,
          e
        );
    }
  }
  function fo(l) {
    return l = Ki(l), io(l);
  }
  var Hi = null;
  function io(l) {
    if (Hi = null, l = ke(l), l !== null) {
      var t = M(l);
      if (t === null) l = null;
      else {
        var e = t.tag;
        if (e === 13) {
          if (l = V(t), l !== null) return l;
          l = null;
        } else if (e === 31) {
          if (l = W(t), l !== null) return l;
          l = null;
        } else if (e === 3) {
          if (t.stateNode.current.memoizedState.isDehydrated)
            return t.tag === 3 ? t.stateNode.containerInfo : null;
          l = null;
        } else t !== l && (l = null);
      }
    }
    return Hi = l, null;
  }
  function h1(l) {
    switch (l) {
      case "beforetoggle":
      case "cancel":
      case "click":
      case "close":
      case "contextmenu":
      case "copy":
      case "cut":
      case "auxclick":
      case "dblclick":
      case "dragend":
      case "dragstart":
      case "drop":
      case "focusin":
      case "focusout":
      case "input":
      case "invalid":
      case "keydown":
      case "keypress":
      case "keyup":
      case "mousedown":
      case "mouseup":
      case "paste":
      case "pause":
      case "play":
      case "pointercancel":
      case "pointerdown":
      case "pointerup":
      case "ratechange":
      case "reset":
      case "seeked":
      case "submit":
      case "toggle":
      case "touchcancel":
      case "touchend":
      case "touchstart":
      case "volumechange":
      case "change":
      case "selectionchange":
      case "textInput":
      case "compositionstart":
      case "compositionend":
      case "compositionupdate":
      case "beforeblur":
      case "afterblur":
      case "beforeinput":
      case "blur":
      case "fullscreenchange":
      case "fullscreenerror":
      case "focus":
      case "hashchange":
      case "popstate":
      case "select":
      case "selectstart":
        return 2;
      case "drag":
      case "dragenter":
      case "dragexit":
      case "dragleave":
      case "dragover":
      case "mousemove":
      case "mouseout":
      case "mouseover":
      case "pointermove":
      case "pointerout":
      case "pointerover":
      case "resize":
      case "scroll":
      case "touchmove":
      case "wheel":
      case "mouseenter":
      case "mouseleave":
      case "pointerenter":
      case "pointerleave":
        return 8;
      case "message":
        switch (gu()) {
          case ku:
            return 2;
          case Ma:
            return 8;
          case hu:
          case mf:
            return 32;
          case Sn:
            return 268435456;
          default:
            return 32;
        }
      default:
        return 32;
    }
  }
  var co = !1, Qu = null, Vu = null, Zu = null, ff = /* @__PURE__ */ new Map(), cf = /* @__PURE__ */ new Map(), Ku = [], my = "mousedown mouseup touchcancel touchend touchstart auxclick dblclick pointercancel pointerdown pointerup dragend dragstart drop compositionend compositionstart keydown keypress keyup input textInput copy cut paste click change contextmenu reset".split(
    " "
  );
  function S1(l, t) {
    switch (l) {
      case "focusin":
      case "focusout":
        Qu = null;
        break;
      case "dragenter":
      case "dragleave":
        Vu = null;
        break;
      case "mouseover":
      case "mouseout":
        Zu = null;
        break;
      case "pointerover":
      case "pointerout":
        ff.delete(t.pointerId);
        break;
      case "gotpointercapture":
      case "lostpointercapture":
        cf.delete(t.pointerId);
    }
  }
  function of(l, t, e, u, a, n) {
    return l === null || l.nativeEvent !== n ? (l = {
      blockedOn: t,
      domEventName: e,
      eventSystemFlags: u,
      nativeEvent: n,
      targetContainers: [a]
    }, t !== null && (t = Eu(t), t !== null && y1(t)), l) : (l.eventSystemFlags |= u, t = l.targetContainers, a !== null && t.indexOf(a) === -1 && t.push(a), l);
  }
  function yy(l, t, e, u, a) {
    switch (t) {
      case "focusin":
        return Qu = of(
          Qu,
          l,
          t,
          e,
          u,
          a
        ), !0;
      case "dragenter":
        return Vu = of(
          Vu,
          l,
          t,
          e,
          u,
          a
        ), !0;
      case "mouseover":
        return Zu = of(
          Zu,
          l,
          t,
          e,
          u,
          a
        ), !0;
      case "pointerover":
        var n = a.pointerId;
        return ff.set(
          n,
          of(
            ff.get(n) || null,
            l,
            t,
            e,
            u,
            a
          )
        ), !0;
      case "gotpointercapture":
        return n = a.pointerId, cf.set(
          n,
          of(
            cf.get(n) || null,
            l,
            t,
            e,
            u,
            a
          )
        ), !0;
    }
    return !1;
  }
  function E1(l) {
    var t = ke(l.target);
    if (t !== null) {
      var e = M(t);
      if (e !== null) {
        if (t = e.tag, t === 13) {
          if (t = V(e), t !== null) {
            l.blockedOn = t, Vt(l.priority, function() {
              g1(e);
            });
            return;
          }
        } else if (t === 31) {
          if (t = W(e), t !== null) {
            l.blockedOn = t, Vt(l.priority, function() {
              g1(e);
            });
            return;
          }
        } else if (t === 3 && e.stateNode.current.memoizedState.isDehydrated) {
          l.blockedOn = e.tag === 3 ? e.stateNode.containerInfo : null;
          return;
        }
      }
    }
    l.blockedOn = null;
  }
  function pi(l) {
    if (l.blockedOn !== null) return !1;
    for (var t = l.targetContainers; 0 < t.length; ) {
      var e = fo(l.nativeEvent);
      if (e === null) {
        e = l.nativeEvent;
        var u = new e.constructor(
          e.type,
          e
        );
        Zi = u, e.target.dispatchEvent(u), Zi = null;
      } else
        return t = Eu(e), t !== null && y1(t), l.blockedOn = e, !1;
      t.shift();
    }
    return !0;
  }
  function T1(l, t, e) {
    pi(l) && e.delete(t);
  }
  function gy() {
    co = !1, Qu !== null && pi(Qu) && (Qu = null), Vu !== null && pi(Vu) && (Vu = null), Zu !== null && pi(Zu) && (Zu = null), ff.forEach(T1), cf.forEach(T1);
  }
  function Bi(l, t) {
    l.blockedOn === t && (l.blockedOn = null, co || (co = !0, i.unstable_scheduleCallback(
      i.unstable_NormalPriority,
      gy
    )));
  }
  var xi = null;
  function A1(l) {
    xi !== l && (xi = l, i.unstable_scheduleCallback(
      i.unstable_NormalPriority,
      function() {
        xi === l && (xi = null);
        for (var t = 0; t < l.length; t += 3) {
          var e = l[t], u = l[t + 1], a = l[t + 2];
          if (typeof u != "function") {
            if (io(u || e) === null)
              continue;
            break;
          }
          var n = Eu(e);
          n !== null && (l.splice(t, 3), t -= 3, Vc(
            n,
            {
              pending: !0,
              data: a,
              method: e.method,
              action: u
            },
            u,
            a
          ));
        }
      }
    ));
  }
  function mn(l) {
    function t(v) {
      return Bi(v, l);
    }
    Qu !== null && Bi(Qu, l), Vu !== null && Bi(Vu, l), Zu !== null && Bi(Zu, l), ff.forEach(t), cf.forEach(t);
    for (var e = 0; e < Ku.length; e++) {
      var u = Ku[e];
      u.blockedOn === l && (u.blockedOn = null);
    }
    for (; 0 < Ku.length && (e = Ku[0], e.blockedOn === null); )
      E1(e), e.blockedOn === null && Ku.shift();
    if (e = (l.ownerDocument || l).$$reactFormReplay, e != null)
      for (u = 0; u < e.length; u += 3) {
        var a = e[u], n = e[u + 1], f = a[El] || null;
        if (typeof n == "function")
          f || A1(e);
        else if (f) {
          var c = null;
          if (n && n.hasAttribute("formAction")) {
            if (a = n, f = n[El] || null)
              c = f.formAction;
            else if (io(a) !== null) continue;
          } else c = f.action;
          typeof c == "function" ? e[u + 1] = c : (e.splice(u, 3), u -= 3), A1(e);
        }
      }
  }
  function b1() {
    function l(n) {
      n.canIntercept && n.info === "react-transition" && n.intercept({
        handler: function() {
          return new Promise(function(f) {
            return a = f;
          });
        },
        focusReset: "manual",
        scroll: "manual"
      });
    }
    function t() {
      a !== null && (a(), a = null), u || setTimeout(e, 20);
    }
    function e() {
      if (!u && !navigation.transition) {
        var n = navigation.currentEntry;
        n && n.url != null && navigation.navigate(n.url, {
          state: n.getState(),
          info: "react-transition",
          history: "replace"
        });
      }
    }
    if (typeof navigation == "object") {
      var u = !1, a = null;
      return navigation.addEventListener("navigate", l), navigation.addEventListener("navigatesuccess", t), navigation.addEventListener("navigateerror", t), setTimeout(e, 100), function() {
        u = !0, navigation.removeEventListener("navigate", l), navigation.removeEventListener("navigatesuccess", t), navigation.removeEventListener("navigateerror", t), a !== null && (a(), a = null);
      };
    }
  }
  function oo(l) {
    this._internalRoot = l;
  }
  Yi.prototype.render = oo.prototype.render = function(l) {
    var t = this._internalRoot;
    if (t === null) throw Error(s(409));
    var e = t.current, u = ne();
    d1(e, u, l, t, null, null);
  }, Yi.prototype.unmount = oo.prototype.unmount = function() {
    var l = this._internalRoot;
    if (l !== null) {
      this._internalRoot = null;
      var t = l.containerInfo;
      d1(l.current, 2, null, l, null, null), Ti(), t[et] = null;
    }
  };
  function Yi(l) {
    this._internalRoot = l;
  }
  Yi.prototype.unstable_scheduleHydration = function(l) {
    if (l) {
      var t = ce();
      l = { blockedOn: null, target: l, priority: t };
      for (var e = 0; e < Ku.length && t !== 0 && t < Ku[e].priority; e++) ;
      Ku.splice(e, 0, l), e === 0 && E1(l);
    }
  };
  var _1 = o.version;
  if (_1 !== "19.3.1")
    throw Error(
      s(
        527,
        _1,
        "19.3.1"
      )
    );
  J.findDOMNode = function(l) {
    var t = l._reactInternals;
    if (t === void 0)
      throw typeof l.render == "function" ? Error(s(188)) : (l = Object.keys(l).join(","), Error(s(268, l)));
    return l = d(t), l = l !== null ? U(l) : null, l = l === null ? null : l.stateNode, l;
  };
  var hy = {
    bundleType: 0,
    version: "19.3.1",
    rendererPackageName: "react-dom",
    currentDispatcherRef: p,
    reconcilerVersion: "19.3.1"
  };
  if (typeof __REACT_DEVTOOLS_GLOBAL_HOOK__ < "u") {
    var qi = __REACT_DEVTOOLS_GLOBAL_HOOK__;
    if (!qi.isDisabled && qi.supportsFiber)
      try {
        x = qi.inject(
          hy
        ), X = qi;
      } catch {
      }
  }
  return rf.createRoot = function(l, t) {
    if (!O(l)) throw Error(s(299));
    var e = !1, u = "", a = vr, n = dr, f = mr;
    return t != null && (t.unstable_strictMode === !0 && (e = !0), t.identifierPrefix !== void 0 && (u = t.identifierPrefix), t.onUncaughtError !== void 0 && (a = t.onUncaughtError), t.onCaughtError !== void 0 && (n = t.onCaughtError), t.onRecoverableError !== void 0 && (f = t.onRecoverableError)), t = r1(
      l,
      1,
      !1,
      null,
      null,
      e,
      u,
      null,
      a,
      n,
      f,
      b1
    ), l[et] = t.current, X0(l), new oo(t);
  }, rf.hydrateRoot = function(l, t, e) {
    if (!O(l)) throw Error(s(299));
    var u = !1, a = "", n = vr, f = dr, c = mr, v = null;
    return e != null && (e.unstable_strictMode === !0 && (u = !0), e.identifierPrefix !== void 0 && (a = e.identifierPrefix), e.onUncaughtError !== void 0 && (n = e.onUncaughtError), e.onCaughtError !== void 0 && (f = e.onCaughtError), e.onRecoverableError !== void 0 && (c = e.onRecoverableError), e.formState !== void 0 && (v = e.formState)), t = r1(
      l,
      1,
      !0,
      t,
      e ?? null,
      u,
      a,
      v,
      n,
      f,
      c,
      b1
    ), t.context = v1(null), e = t.current, u = ne(), u = Wl(u), a = Nu(u), a.callback = null, Cu(e, a, u), e = u, t.current.lanes = e, gt(t, e), Je(t), l[et] = t.current, X0(l), new Yi(t);
  }, rf.version = "19.3.1", rf;
}
var p1;
function Dy() {
  if (p1) return vo.exports;
  p1 = 1;
  function i() {
    if (!(typeof __REACT_DEVTOOLS_GLOBAL_HOOK__ > "u" || typeof __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE != "function"))
      try {
        __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE(i);
      } catch (o) {
        console.error(o);
      }
  }
  return i(), vo.exports = My(), vo.exports;
}
var Ry = Dy();
const Ny = [{ src: "https://images.unsplash.com/photo-1619896849560-f92c4330f1a6?auto=format&fit=crop&w=1200&q=80", alt: "A woman backlit by a low sun" }, { src: "https://images.unsplash.com/photo-1596999380413-92d171935be8?auto=format&fit=crop&w=1200&q=80", alt: "An orange umbrella on a beach under a clear sky" }, { src: "https://images.unsplash.com/photo-1760445529402-3accb85b4dfc?auto=format&fit=crop&w=1200&q=80", alt: "Wooden shelves striped with evening sun" }, { src: "https://images.unsplash.com/photo-1643804158865-df09560b2bcc?auto=format&fit=crop&w=1200&q=80", alt: "A film camera on a wooden table" }, { src: "https://images.unsplash.com/photo-1637051611188-115e3add7d5a?auto=format&fit=crop&w=1200&q=80", alt: "A bay at dusk washed with an orange light leak" }, { src: "https://images.unsplash.com/photo-1716015110555-4e4e3105bc6d?auto=format&fit=crop&w=1200&q=80", alt: "Late sun and a shadow above a vase of roses" }], Xi = {
  spinRate: 16,
  startAngle: 0,
  tilt: 6,
  distance: 32,
  offsetX: 0,
  offsetY: 0,
  cardSize: 100,
  cardMin: 27,
  cardMax: 43,
  jitter: 15,
  roll: 4,
  seed: 7,
  cardBrightness: 100,
  groundColor: "#F4F4F3",
  imagePad: 8,
  sideColor: "#625A56",
  extrude: 4,
  condense: 80,
  textOffset: 0,
  textOpacity: 100,
  dragStrength: 50,
  damping: 50,
  hoverTilt: 12,
  hoverEase: 40,
  hover: 50,
  grain: 0,
  vignette: 0
}, B1 = { into: {}, out: { hover: "advanced" } }, Cy = { advanced: Xi };
function Uy(i) {
  var r, s;
  const o = { ...i };
  for (const [O, M] of Object.entries(B1.into)) o[O] = ((r = i == null ? void 0 : i[M]) == null ? void 0 : r[O]) ?? ((s = Cy[M]) == null ? void 0 : s[O]);
  for (const [O, M] of Object.entries(B1.out))
    o[O] !== void 0 && (o[M] = { ...o[M] ?? {}, [O]: o[O] });
  return o;
}
const yn = Math.PI / 180, jt = 2048, Hy = Math.PI * (3 - Math.sqrt(5)), py = `url("data:image/svg+xml;utf8,${encodeURIComponent(
  "<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 1.4 -0.2'/></filter><rect width='100%' height='100%' filter='url(#n)'/></svg>"
)}")`;
function x1(i) {
  const o = String(i || "").trim();
  if (o[0] === "#") {
    let s = o.slice(1);
    (s.length === 3 || s.length === 4) && (s = s.split("").map((M) => M + M).join(""));
    const O = parseInt(s.slice(0, 6), 16);
    return [O >> 16 & 255, O >> 8 & 255, O & 255];
  }
  const r = o.match(/rgba?\(([^)]+)\)/);
  if (r) {
    const s = r[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat);
    return [s[0] || 0, s[1] || 0, s[2] || 0];
  }
  return [168, 168, 169];
}
function By(i, o, r) {
  const s = x1(i), O = x1(o);
  return `rgb(${Math.round(s[0] + (O[0] - s[0]) * r)},${Math.round(s[1] + (O[1] - s[1]) * r)},${Math.round(s[2] + (O[2] - s[2]) * r)})`;
}
function xy(i) {
  let o = i >>> 0 || 1;
  return () => {
    o = o + 1831565813 >>> 0;
    let r = o;
    return r = Math.imul(r ^ r >>> 15, r | 1), r ^= r + Math.imul(r ^ r >>> 7, r | 61), ((r ^ r >>> 14) >>> 0) / 4294967296;
  };
}
const ho = (i, o, r) => Math.min(r, Math.max(o, i));
function dt(i, o, r, s, O, M) {
  const V = i.createLinearGradient(o, r, s, O);
  for (const [W, L] of M) V.addColorStop(W, L);
  return V;
}
function So(i, o, r, s, O, M) {
  const V = i.createRadialGradient(o, r, s, o, r, O);
  for (const [W, L] of M) V.addColorStop(W, L);
  return V;
}
function Fe(i, o, r, s, O, M) {
  M = Math.min(M, s / 2, O / 2), i.beginPath(), i.moveTo(o + M, r), i.arcTo(o + s, r, o + s, r + O, M), i.arcTo(o + s, r + O, o, r + O, M), i.arcTo(o, r + O, o, r, M), i.arcTo(o, r, o + s, r, M), i.closePath();
}
function Rl(i, o, r, s, O, M = 0) {
  i.beginPath(), i.ellipse(o, r, Math.max(0.1, s), Math.max(0.1, O), M, 0, Math.PI * 2);
}
function Fu(i, o, r, s, O) {
  i.fillStyle = "rgba(0,0,0,0.10)", Rl(i, o, r, s, O), i.fill();
}
const Gi = (i, o, r) => dt(i, o, 0, r, 0, [[0, "#B9B9B9"], [0.45, "#FAFAFA"], [1, "#A9A9A9"]]), Y1 = [
  { a: 0.8, g: "#F4F4F3", d: (i, o, r) => {
    const s = o * 0.44, O = (o - s) / 2, M = r * 0.2, V = r * 0.48;
    Fu(i, o / 2, M + V + r * 0.1, s * 0.62, r * 0.025), i.fillStyle = dt(i, O, 0, O + s, 0, [[0, "#DCDCDA"], [0.35, "#FFFFFF"], [1, "#D2D2D0"]]), Fe(i, O, M, s, V, s * 0.28), i.fill(), i.fillStyle = dt(i, O, 0, O + s, 0, [[0, "#BDB8B2"], [0.4, "#E3DFDA"], [1, "#B5AFA6"]]), Fe(i, O + s * 0.02, M + V - 2, s * 0.96, r * 0.09, 4), i.fill();
  } },
  { a: 0.9, g: "#DCDAD9", d: (i, o, r) => {
    const s = o * 0.36, O = r * 0.58, M = (o - s) / 2, V = r * 0.18;
    Fu(i, o / 2, V + O + r * 0.04, s * 0.6, r * 0.03), i.fillStyle = dt(i, M, V, M + s, V + O, [[0, "#F2C0AE"], [0.5, "#D0907C"], [1, "#A9604F"]]), Fe(i, M, V, s, O, s / 2), i.fill(), i.strokeStyle = "#8C4E40", i.lineWidth = o * 0.014, Rl(i, o / 2, V + O * 0.32, s * 0.22, s * 0.22), i.stroke(), i.fillStyle = "#7A4034", Rl(i, o / 2, V + O * 0.32, s * 0.07, s * 0.07), i.fill();
  } },
  { a: 0.78, g: "#978C84", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, 0, o, r, [[0, "#B0A69D"], [1, "#847970"]]), i.fillRect(0, 0, o, r);
    let s = o * 0.28;
    i.fillStyle = Gi(i, s - o * 0.05, s + o * 0.05), Fe(i, s - o * 0.045, r * 0.12, o * 0.09, r * 0.36, o * 0.04), i.fill(), Fe(i, s - o * 0.03, r * 0.46, o * 0.06, r * 0.42, o * 0.03), i.fill(), s = o * 0.5, i.fillStyle = Gi(i, s - o * 0.06, s + o * 0.06);
    for (let O = 0; O < 4; O++) i.fillRect(s - o * 0.05 + O * o * 0.028, r * 0.12, o * 0.016, r * 0.16);
    Fe(i, s - o * 0.055, r * 0.26, o * 0.11, r * 0.08, o * 0.03), i.fill(), Fe(i, s - o * 0.025, r * 0.32, o * 0.05, r * 0.56, o * 0.025), i.fill(), s = o * 0.72, i.fillStyle = Gi(i, s - o * 0.09, s + o * 0.09), Rl(i, s, r * 0.24, o * 0.085, r * 0.12), i.fill(), Fe(i, s - o * 0.022, r * 0.34, o * 0.044, r * 0.54, o * 0.022), i.fill();
  } },
  { a: 0.85, g: "#F7F7F6", d: (i, o, r) => {
    const s = o * 0.36, O = o / 2, M = r * 0.42;
    i.fillStyle = dt(i, 0, r * 0.78, 0, r * 0.95, [[0, "#B08A5A"], [1, "#7A5A34"]]), i.fillRect(o * 0.3, r * 0.8, o * 0.4, r * 0.12), i.fillStyle = So(i, O, M, s * 0.1, s, [[0, "#FFD58A"], [0.5, "#F0AE52"], [0.85, "#E3A34F"], [1, "#C47A2C"]]), Rl(i, O, M, s, s), i.fill(), i.fillStyle = dt(i, O - s, M - s, O + s, M + s, [[0, "rgba(255,255,255,0)"], [0.45, "rgba(255,240,200,0.45)"], [0.55, "rgba(255,255,255,0)"]]), Rl(i, O, M, s, s), i.fill(), i.strokeStyle = "rgba(160,90,20,0.25)", i.lineWidth = o * 6e-3, Rl(i, O, M, s * 0.5, s * 0.5), i.stroke(), Rl(i, O, M, s * 0.72, s * 0.72), i.stroke(), i.fillStyle = "#F2C27A", Rl(i, O, M, s * 0.24, s * 0.24), i.fill(), i.fillStyle = "#F7F7F6", Rl(i, O, M, s * 0.09, s * 0.09), i.fill();
  } },
  { a: 0.8, g: "#FAFAFA", d: (i, o, r) => {
    Fu(i, o * 0.5, r * 0.88, o * 0.3, r * 0.03), i.save(), i.translate(o * 0.5, r * 0.5), i.rotate(-0.1);
    const s = o * 0.66, O = r * 0.68;
    i.fillStyle = "#E3A34F", i.fillRect(-s / 2, -O / 2, s, O), i.fillStyle = "#CF8A36", i.fillRect(-s / 2, -O / 2, s, O * 0.07), i.fillStyle = "#FAFAFA";
    for (let M = 0; M < 3; M++) for (let V = 0; V < 5; V++)
      Rl(i, -s * 0.32 + V * s * 0.16, -O * 0.28 + M * O * 0.12, s * 0.025, s * 0.025), i.fill();
    i.fillStyle = "#C47E30";
    for (let M = 0; M < 4; M++) i.fillRect(-s * 0.36, O * 0.08 + M * O * 0.08, s * (0.5 - M * 0.08), O * 0.02);
    i.restore();
  } },
  { a: 0.85, g: "#6E6E6E", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, 0, 0, r, [[0, "#8C8C8C"], [1, "#4A4A4A"]]), i.fillRect(0, 0, o, r);
    const s = o * 0.3, O = o * 0.4, M = r * 0.3, V = r * 0.76;
    i.fillStyle = "rgba(0,0,0,0.25)", Rl(i, o / 2, V + r * 0.03, O * 0.6, r * 0.04), i.fill(), i.fillStyle = dt(i, s, 0, s + O, 0, [[0, "#8A8A8A"], [0.3, "#F4F4F4"], [0.55, "#A4A4A4"], [0.8, "#E2E2E2"], [1, "#7A7A7A"]]), i.fillRect(s, M, O, V - M), Rl(i, o / 2, V, O / 2, r * 0.05), i.fill(), i.beginPath();
    for (let W = 0; W < 10; W++) {
      const L = s + O * W / 10;
      i.moveTo(L, M), i.lineTo(L + O / 20, M - r * 0.045), i.lineTo(L + O / 10, M);
    }
    i.fillStyle = "#D0D0D0", i.fill(), i.fillStyle = "#2B2B2B", Rl(i, o / 2, M, O / 2, r * 0.05), i.fill(), i.strokeStyle = "#DCDCDC", i.lineWidth = o * 0.01, i.stroke();
  } },
  { a: 1.45, g: "#F4F4F3", d: (i, o, r) => {
    i.strokeStyle = "#241F1F", i.lineWidth = r * 0.07, i.lineCap = "round", i.beginPath(), i.arc(o * 0.5, r * 0.72, o * 0.27, Math.PI * 1.08, Math.PI * 1.92), i.stroke(), i.fillStyle = "#050304", Rl(i, o * 0.25, r * 0.66, o * 0.07, r * 0.16, -0.35), i.fill(), Rl(i, o * 0.75, r * 0.66, o * 0.07, r * 0.16, 0.35), i.fill(), i.fillStyle = "#5A5450", Rl(i, o * 0.26, r * 0.62, o * 0.025, r * 0.05, -0.35), i.fill();
  } },
  { a: 0.72, g: "#CFCAC4", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, 0, 0, r, [[0, "#DCD7D1"], [0.72, "#BDB6AE"], [0.72, "#9E968D"], [1, "#8A8279"]]), i.fillRect(0, 0, o, r), i.fillStyle = "#625A56", i.fillRect(o * 0.08, r * 0.12, o * 0.1, r * 0.62), i.fillStyle = "#8A817C";
    for (let s = 0; s < 4; s++) i.fillRect(o * 0.08, r * (0.2 + s * 0.14), o * 0.1, r * 0.015);
    i.fillStyle = "#D9C6A8", i.fillRect(o * 0.42, r * 0.28, o * 0.32, r * 0.26), i.fillStyle = "#C9B391", i.fillRect(o * 0.38, r * 0.54, o * 0.4, r * 0.06), i.fillStyle = "#8E7A5E", i.fillRect(o * 0.4, r * 0.6, o * 0.03, r * 0.18), i.fillRect(o * 0.73, r * 0.6, o * 0.03, r * 0.18);
  } },
  { a: 0.85, g: "#F2F0EC", d: (i, o, r) => {
    const s = ["#22B8D8", "#E0408A", "#F2D02A", "#6CC04A", "#F07A2A", "#7A4CE0"];
    [[0.35, 0.35, 0.2], [0.62, 0.3, 0.16], [0.5, 0.58, 0.22], [0.28, 0.7, 0.14], [0.72, 0.66, 0.15], [0.55, 0.84, 0.1]].forEach(([M, V, W], L) => {
      i.fillStyle = s[L], Rl(i, o * M, r * V, o * W, o * W * 0.9), i.fill();
    }), i.fillStyle = "#1A1A1A", Rl(i, o * 0.5, r * 0.5, o * 0.03, o * 0.03), i.fill();
  } },
  { a: 1.2, g: "#2A1E18", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, 0, 0, r, [[0, "#3A2A20"], [1, "#1A120E"]]), i.fillRect(0, 0, o, r), i.fillStyle = dt(i, 0, r * 0.12, 0, r * 0.7, [[0, "#FFD58A"], [1, "#E8782A"]]), i.fillRect(o * 0.3, r * 0.12, o * 0.55, r * 0.58), i.fillStyle = "#1E140F", i.fillRect(o * 0.56, r * 0.12, o * 0.025, r * 0.58), i.fillRect(o * 0.3, r * 0.4, o * 0.55, r * 0.02), i.fillStyle = So(i, o * 0.58, r * 0.85, 0, o * 0.4, [[0, "rgba(240,150,60,0.6)"], [1, "rgba(240,150,60,0)"]]), i.fillRect(0, r * 0.7, o, r * 0.3);
  } },
  { a: 1.5, g: "#F4F4F3", d: (i, o, r) => {
    const s = [0.24, 0.5, 0.76], O = [0.42, 0.34, 0.38], M = [["#EADBC2", "#C7B08C"], ["#E8D6BC", "#BFA682"], ["#E9B9A4", "#B87A64"]];
    s.forEach((V, W) => {
      const L = o * V, d = o * 0.1, U = r * (0.8 - O[W]);
      Fu(i, L, r * 0.8, d * 1.1, r * 0.03), i.fillStyle = dt(i, L - d, 0, L + d, 0, [[0, M[W][1]], [0.4, M[W][0]], [1, M[W][1]]]), i.fillRect(L - d, U, d * 2, r * 0.8 - U), Rl(i, L, r * 0.8, d, r * 0.035), i.fill(), i.fillStyle = M[W][0], Rl(i, L, U, d, r * 0.035), i.fill();
    });
  } },
  { a: 0.72, g: "#EDEDEC", d: (i, o, r) => {
    const s = o / 2;
    Fu(i, s, r * 0.87, o * 0.22, r * 0.03), i.beginPath(), i.moveTo(s - o * 0.08, r * 0.18), i.lineTo(s + o * 0.08, r * 0.18), i.bezierCurveTo(s + o * 0.08, r * 0.32, s + o * 0.3, r * 0.42, s + o * 0.24, r * 0.66), i.bezierCurveTo(s + o * 0.2, r * 0.8, s + o * 0.14, r * 0.86, s, r * 0.86), i.bezierCurveTo(s - o * 0.14, r * 0.86, s - o * 0.2, r * 0.8, s - o * 0.24, r * 0.66), i.bezierCurveTo(s - o * 0.3, r * 0.42, s - o * 0.08, r * 0.32, s - o * 0.08, r * 0.18), i.closePath(), i.fillStyle = dt(i, s - o * 0.3, 0, s + o * 0.3, 0, [[0, "#D4D4D2"], [0.4, "#FFFFFF"], [1, "#C8C8C6"]]), i.fill();
  } },
  { a: 1.15, g: "#EFE9E2", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, r * 0.2, o, r, [[0, "#D98C72"], [1, "#A6563F"]]), i.beginPath(), i.moveTo(0, r), i.lineTo(0, r * 0.38), i.quadraticCurveTo(o * 0.5, r * 0.02, o, r * 0.34), i.lineTo(o, r), i.closePath(), i.fill(), i.fillStyle = "rgba(255,220,200,0.35)", i.beginPath(), i.moveTo(0, r * 0.38), i.quadraticCurveTo(o * 0.5, r * 0.02, o, r * 0.34), i.lineTo(o, r * 0.42), i.quadraticCurveTo(o * 0.5, r * 0.12, 0, r * 0.46), i.closePath(), i.fill();
  } },
  { a: 0.55, g: "#E6E6E6", d: (i, o, r) => {
    i.fillStyle = "#0E0E0E", i.fillRect(o * 0.14, r * 0.06, o * 0.72, r * 0.88), i.fillStyle = "#F2F2F2", Rl(i, o * 0.5, r * 0.3, o * 0.14, r * 0.08), i.fill(), Rl(i, o * 0.5, r * 0.6, o * 0.14, r * 0.1), i.fill(), i.fillStyle = "#9A9A9A", i.fillRect(o * 0.47, r * 0.38, o * 0.06, r * 0.12);
  } },
  { a: 1.1, g: "#F6F6F5", d: (i, o, r) => {
    Fu(i, o * 0.5, r * 0.8, o * 0.3, r * 0.05), i.fillStyle = So(i, o * 0.46, r * 0.44, 0, o * 0.38, [[0, "#FFFFFF"], [0.55, "#C4C4C4"], [0.85, "#ECECEC"], [1, "#A8A8A8"]]), Rl(i, o * 0.5, r * 0.5, o * 0.36, r * 0.3, -0.2), i.fill(), i.fillStyle = "#8A8A8A", Rl(i, o * 0.5, r * 0.5, o * 0.06, r * 0.05, -0.2), i.fill();
  } },
  { a: 1, g: "#FBFBFB", d: (i, o, r) => {
    Fu(i, o * 0.54, r * 0.82, o * 0.3, r * 0.04), i.fillStyle = "#0A0A0A", i.beginPath(), i.moveTo(o * 0.3, r * 0.2), i.lineTo(o * 0.42, r * 0.2), i.lineTo(o * 0.46, r * 0.55), i.lineTo(o * 0.74, r * 0.55), i.lineTo(o * 0.74, r * 0.8), i.lineTo(o * 0.68, r * 0.8), i.lineTo(o * 0.68, r * 0.64), i.lineTo(o * 0.42, r * 0.64), i.lineTo(o * 0.4, r * 0.8), i.lineTo(o * 0.34, r * 0.8), i.closePath(), i.fill();
  } },
  { a: 1.3, g: "#EEEEED", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, r * 0.42, 0, r * 0.48, [[0, "#C9C9C9"], [1, "#8E8E8E"]]), i.fillRect(o * 0.12, r * 0.42, o * 0.76, r * 0.06), i.fillStyle = Gi(i, o * 0.42, o * 0.58), Fe(i, o * 0.43, r * 0.48, o * 0.14, r * 0.22, o * 0.03), i.fill(), Fu(i, o * 0.5, r * 0.74, o * 0.2, r * 0.03);
  } },
  { a: 1.45, g: "#C4C4C4", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, 0, 0, r, [[0, "#D0D0D0"], [1, "#A8A8A8"]]), i.fillRect(0, 0, o, r), i.fillStyle = "#7A7A7A", i.fillRect(o * 0.06, r * 0.15, o * 0.38, r * 0.7), i.fillStyle = "#E8E8E8", i.fillRect(o * 0.1, r * 0.2, o * 0.14, r * 0.3), i.fillStyle = "#3A3A3A", i.fillRect(o * 0.28, r * 0.55, o * 0.12, r * 0.25), i.fillStyle = dt(i, o * 0.55, 0, o * 0.95, 0, [[0, "#BDBDBD"], [0.5, "#F4F4F4"], [1, "#A0A0A0"]]), i.fillRect(o * 0.58, r * 0.35, o * 0.3, r * 0.3), i.fillStyle = "#E6E6E6", Rl(i, o * 0.88, r * 0.5, o * 0.06, r * 0.15), i.fill(), i.strokeStyle = "#8A8A8A", i.lineWidth = o * 8e-3;
    for (let s = 1; s < 5; s++)
      i.beginPath(), i.moveTo(o * (0.58 + s * 0.06), r * 0.35), i.lineTo(o * (0.58 + s * 0.06), r * 0.65), i.stroke();
  } },
  { a: 0.85, g: "#F7F7F6", d: (i, o, r) => {
    for (const s of [0, 1])
      i.save(), i.translate(o * (0.4 + 0.2 * s), r * 0.5), i.rotate(s ? 0.06 : -0.06), i.fillStyle = dt(i, -o * 0.03, 0, o * 0.03, 0, [[0, "#C8B48E"], [0.5, "#E8D8B8"], [1, "#BCA27A"]]), i.fillRect(-o * 0.03, -r * 0.36, o * 0.06, r * 0.6), i.fillStyle = "#3A3A3A", i.fillRect(-o * 0.03, r * 0.24, o * 0.06, r * 0.12), i.restore();
  } },
  { a: 0.6, g: "#6A6A6A", d: (i, o, r) => {
    i.fillStyle = dt(i, 0, 0, 0, r, [[0, "#7A7A7A"], [1, "#4E4E4E"]]), i.fillRect(0, 0, o, r), i.fillStyle = "#111111", Rl(i, o * 0.5, r * 0.3, o * 0.16, o * 0.16), i.fill(), Fe(i, o * 0.36, r * 0.42, o * 0.28, r * 0.4, o * 0.06), i.fill(), i.fillStyle = "rgba(255,255,255,0.7)", Rl(i, o * 0.45, r * 0.27, o * 0.04, o * 0.06), i.fill();
  } }
], Yy = [[0, "#CFCAC4"], [2, "#B5AFA6"], [3, "#FFFFFF"], [11, "#DCDAD9"], [4, "#F0EEEA"]];
function qy(i) {
  const o = i.getContext("2d"), r = Math.floor(jt / 5), s = 6;
  return Y1.map((M) => ({ art: M, ground: M.g, flip: !1 })).concat(
    Yy.map(([M, V]) => ({ art: Y1[M], ground: V, flip: !0 }))
  ).map((M, V) => {
    const W = V % 5 * r, L = Math.floor(V / 5) * r;
    o.fillStyle = M.ground, o.fillRect(W, L, r, r);
    const d = r - 2 * s;
    let U, b;
    M.art.a >= 1 ? (U = d, b = d / M.art.a) : (b = d, U = d * M.art.a);
    const H = W + (r - U) / 2, ul = L + (r - b) / 2;
    return o.save(), o.beginPath(), o.rect(H, ul, U, b), o.clip(), o.translate(H, ul), M.flip && (o.translate(U, 0), o.scale(-1, 1)), o.fillStyle = M.ground, o.fillRect(0, 0, U, b), M.art.d(o, U, b), o.restore(), { a: M.art.a, uv: [(H + 1) / jt, (ul + 1) / jt, (H + U - 1) / jt, (ul + b - 1) / jt] };
  });
}
function Gy(i) {
  let o = i != null && i.fontFamily ? String(i.fontFamily) : '"Helvetica Neue", Helvetica, Arial';
  /sans-serif|serif|monospace/.test(o) || (o += ", sans-serif");
  const r = parseFloat(i == null ? void 0 : i.fontSize) || 60;
  let s = 0;
  const O = i == null ? void 0 : i.letterSpacing;
  return typeof O == "string" ? O.endsWith("em") ? s = parseFloat(O) || 0 : O.endsWith("px") && (s = (parseFloat(O) || 0) / r) : typeof O == "number" && (s = O / r), { family: o, weight: (i == null ? void 0 : i.fontWeight) ?? 700, style: (i == null ? void 0 : i.fontStyle) ?? "normal", size: r, ls: s };
}
function Xy(i, o, r, s, O, M, V, W, L) {
  const d = i.getContext("2d"), U = s * L, b = `${r.style} ${r.weight} ${U}px ${r.family}`, H = `${r.style} ${r.weight} ${U * 0.42}px ${r.family}`, ul = [];
  for (const Q of o) {
    const Pl = /[®™©°]/.test(Q), Zl = ul[ul.length - 1];
    Zl && Zl.s === Pl ? Zl.t += Q : ul.push({ t: Q, s: Pl });
  }
  const Yl = (Q) => {
    "letterSpacing" in Q && (Q.letterSpacing = `${r.ls * U}px`);
  };
  Yl(d);
  const Hl = ul.map((Q) => (d.font = Q.s ? H : b, d.measureText(Q.t).width));
  d.font = b;
  const cl = d.measureText("H").actualBoundingBoxAscent || U * 0.72, kl = W / 100, Vl = Math.max(0, V * L * (s / 60)), $t = Hl.reduce((Q, Pl) => Q + Pl, 0) * kl, Nt = Math.ceil(U * 0.2);
  i.width = Math.max(2, Math.ceil($t + Vl + Nt * 2)), i.height = Math.max(2, Math.ceil(U * 1.3 + Vl + Nt * 2));
  const pt = i.height / 2 + cl / 2 - Vl / 2;
  d.clearRect(0, 0, i.width, i.height), d.textBaseline = "alphabetic";
  const at = (Q, Pl, Zl) => {
    d.fillStyle = Zl;
    let mt = Nt;
    ul.forEach((lt, Bt) => {
      d.font = lt.s ? H : b, Yl(d), d.save(), d.translate(mt + Q, (lt.s ? pt - cl + cl * 0.42 : pt) + Pl), d.scale(kl, 1), d.fillText(lt.t, 0, 0), d.restore(), mt += Hl[Bt] * kl;
    });
  }, P = Math.ceil(Vl);
  for (let Q = P; Q >= 1; Q--) at(Q * 0.7, Q, By(M, O, 0.35 * (1 - Q / P)));
  return at(0, 0, O), { w: i.width / L, h: i.height / L };
}
const jy = (i) => i && typeof i == "object" && "image" in i ? i.image : i, Ly = (i) => i && typeof i == "object" && typeof i.offsetY == "number" ? i.offsetY : 0, Qy = 0.35, Vy = (i) => (Array.isArray(i) ? i : []).map((o) => {
  const r = jy(o);
  return { src: typeof r == "string" ? r : r == null ? void 0 : r.src, offsetY: Ly(o) };
}).filter((o) => typeof o.src == "string" && o.src.length > 0), Zy = `#version 300 es
precision highp float;
layout(location=0) in vec2 aCorner;
layout(location=1) in vec3 aCenter;
layout(location=2) in vec3 aRight;
layout(location=3) in vec3 aUp;
layout(location=4) in vec4 aUv;
layout(location=5) in float aWhich;
uniform mat3 uRot;
uniform float uDist;
uniform vec2 uF;
uniform vec2 uOff;
uniform vec2 uNF;
out vec2 vUv;
out float vWhich;
out float vFace;
out vec2 vCorner;
void main(){
  vCorner = aCorner;
  vec3 local = aCenter + aCorner.x * aRight + aCorner.y * aUp;
  vec3 wp = uRot * local;
  vec3 nc = uRot * aCenter;
  vec3 toCam = vec3(0.0, 0.0, uDist) - nc;
  vFace = dot(nc, toCam);
  vec3 v = wp - vec3(0.0, 0.0, uDist);
  float w = max(-v.z, 1e-4);
  float n = uNF.x, f = uNF.y;
  float zc = (w * (f + n) - 2.0 * f * n) / max(f - n, 1e-4);
  gl_Position = vec4(v.x * uF.x + uOff.x * w, v.y * uF.y + uOff.y * w, zc, w);
  vUv = mix(aUv.xy, aUv.zw, vec2(aCorner.x * 0.5 + 0.5, 0.5 - aCorner.y * 0.5));
  vWhich = aWhich;
}`, Ky = `#version 300 es
precision highp float;
in vec2 vUv;
in float vWhich;
in float vFace;
in vec2 vCorner;
uniform sampler2D uArt;
uniform sampler2D uUp;
uniform float uBright;
out vec4 o;
void main(){
  if (vFace <= 0.0) discard;
  // Edge coverage in screen pixels: a one-pixel ramp along the outline, so card edges stay smooth
  // and even at any angle whether or not the browser gives the canvas MSAA.
  vec2 e = (1.0 - abs(vCorner)) / max(fwidth(vCorner), vec2(1e-6));
  float cov = clamp(min(e.x, e.y), 0.0, 1.0);
  if (cov <= 0.0) discard;
  vec3 a = texture(uArt, vUv).rgb;
  vec3 b = texture(uUp, vUv).rgb;
  vec3 c = mix(a, b, step(0.5, vWhich));
  o = vec4(clamp(c * uBright, 0.0, 1.0) * cov, cov);
}`, Jy = `#version 300 es
precision highp float;
layout(location=0) in vec2 aCorner;
uniform vec2 uCenter;
uniform vec2 uHalf;
uniform float uZ;
out vec2 vUv;
void main(){
  gl_Position = vec4(uCenter + aCorner * uHalf, uZ, 1.0);
  vUv = vec2(aCorner.x * 0.5 + 0.5, 0.5 - aCorner.y * 0.5);
}`, Fy = `#version 300 es
precision highp float;
in vec2 vUv;
uniform sampler2D uTex;
uniform float uAlpha;
out vec4 o;
void main(){ o = texture(uTex, vUv) * uAlpha; }`, wy = /* @__PURE__ */ new Map();
let vf = null;
function Wy(i) {
  i = Uy(i);
  const { style: o } = i, r = i.background || "#000000", s = { ...Xi, ...i.advanced ?? {} }, O = Wu.useRef(null), M = Wu.useRef(null), V = Wu.useRef(i);
  return V.current = i, Wu.useEffect(() => {
    var Sn, Da, yf;
    const W = O.current, L = M.current;
    if (!W || !L) return;
    const d = L.getContext("webgl2", { antialias: !0, alpha: !0, premultipliedAlpha: !0 });
    if (!d) return;
    const U = (x, X) => {
      const C = d.createShader(x);
      if (d.shaderSource(C, X), d.compileShader(C), !d.getShaderParameter(C, d.COMPILE_STATUS)) throw new Error(d.getShaderInfoLog(C) || "shader");
      return C;
    }, b = (x, X) => {
      const C = d.createProgram(), I = U(d.VERTEX_SHADER, x), Nl = U(d.FRAGMENT_SHADER, X);
      if (d.attachShader(C, I), d.attachShader(C, Nl), d.linkProgram(C), !d.getProgramParameter(C, d.LINK_STATUS)) throw new Error(d.getProgramInfoLog(C) || "link");
      return d.deleteShader(I), d.deleteShader(Nl), C;
    }, H = (x, X) => {
      const C = d.getUniformLocation(x, X);
      if (C === null) throw new Error("uniform " + X);
      return C;
    }, ul = b(Zy, Ky), Yl = b(Jy, Fy), Hl = {
      rot: H(ul, "uRot"),
      dist: H(ul, "uDist"),
      f: H(ul, "uF"),
      off: H(ul, "uOff"),
      nf: H(ul, "uNF"),
      art: H(ul, "uArt"),
      up: H(ul, "uUp"),
      bright: H(ul, "uBright")
    }, cl = {
      center: H(Yl, "uCenter"),
      half: H(Yl, "uHalf"),
      z: H(Yl, "uZ"),
      tex: H(Yl, "uTex"),
      alpha: H(Yl, "uAlpha")
    }, kl = d.createBuffer();
    d.bindBuffer(d.ARRAY_BUFFER, kl), d.bufferData(d.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), d.STATIC_DRAW);
    const Vl = d.createBuffer(), $t = d.createVertexArray();
    d.bindVertexArray($t), d.bindBuffer(d.ARRAY_BUFFER, kl), d.enableVertexAttribArray(0), d.vertexAttribPointer(0, 2, d.FLOAT, !1, 0, 0), d.bindBuffer(d.ARRAY_BUFFER, Vl);
    const Nt = 56, pt = [[1, 3, 0], [2, 3, 12], [3, 3, 24], [4, 4, 36], [5, 1, 52]];
    for (const [x, X, C] of pt)
      d.enableVertexAttribArray(x), d.vertexAttribPointer(x, X, d.FLOAT, !1, Nt, C), d.vertexAttribDivisor(x, 1);
    const at = d.createVertexArray();
    d.bindVertexArray(at), d.bindBuffer(d.ARRAY_BUFFER, kl), d.enableVertexAttribArray(0), d.vertexAttribPointer(0, 2, d.FLOAT, !1, 0, 0), d.bindVertexArray(null);
    const P = d.getExtension("EXT_texture_filter_anisotropic"), Q = () => {
      const x = d.createTexture();
      return d.bindTexture(d.TEXTURE_2D, x), d.texImage2D(d.TEXTURE_2D, 0, d.RGBA, 1, 1, 0, d.RGBA, d.UNSIGNED_BYTE, new Uint8Array([244, 244, 243, 255])), d.texParameteri(d.TEXTURE_2D, d.TEXTURE_WRAP_S, d.CLAMP_TO_EDGE), d.texParameteri(d.TEXTURE_2D, d.TEXTURE_WRAP_T, d.CLAMP_TO_EDGE), d.texParameteri(d.TEXTURE_2D, d.TEXTURE_MIN_FILTER, d.LINEAR), d.texParameteri(d.TEXTURE_2D, d.TEXTURE_MAG_FILTER, d.LINEAR), x;
    }, Pl = (x, X, C) => {
      if (d.bindTexture(d.TEXTURE_2D, x), d.pixelStorei(d.UNPACK_PREMULTIPLY_ALPHA_WEBGL, !0), d.pixelStorei(d.UNPACK_FLIP_Y_WEBGL, !1), d.texImage2D(d.TEXTURE_2D, 0, d.RGBA, d.RGBA, d.UNSIGNED_BYTE, X), C) {
        if (d.generateMipmap(d.TEXTURE_2D), d.texParameteri(d.TEXTURE_2D, d.TEXTURE_MIN_FILTER, d.LINEAR_MIPMAP_LINEAR), P) {
          const I = d.getParameter(P.MAX_TEXTURE_MAX_ANISOTROPY_EXT) || 1;
          d.texParameterf(d.TEXTURE_2D, P.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, I));
        }
      } else
        d.texParameteri(d.TEXTURE_2D, d.TEXTURE_MIN_FILTER, d.LINEAR);
    }, Zl = Q(), mt = Q(), lt = Q(), Bt = document.createElement("canvas");
    Bt.width = Bt.height = jt;
    const Ee = qy(Bt);
    Pl(Zl, Bt, !0);
    const Kl = wy;
    let N = 0;
    const Z = document.createElement("canvas");
    Z.width = Z.height = jt;
    let K = "", yl = [];
    const Sl = (x, X, C) => {
      const I = x.map((nl) => nl.src);
      for (const nl of I) {
        if (Kl.has(nl)) continue;
        const jl = new Image();
        jl.crossOrigin = "anonymous";
        const tt = { img: jl, ok: !1 };
        jl.onload = () => {
          tt.ok = !0, N++;
        }, jl.onerror = () => {
          N++;
        }, jl.src = nl, Kl.set(nl, tt);
      }
      const Nl = x.map((nl) => nl.src + "@" + nl.offsetY).join("|") + "#" + N + X + C;
      if (Nl === K) return;
      K = Nl;
      const Cl = Z.getContext("2d");
      Cl.clearRect(0, 0, jt, jt);
      const dl = Math.floor(jt / 6), ql = Math.floor(jt / 5), Jl = 6;
      let w = !1;
      if (yl = I.slice(0, 30).map((nl, jl) => {
        const tt = Kl.get(nl);
        if (!tt || !tt.ok) return null;
        const Fl = tt.img.naturalWidth || 512, Ll = tt.img.naturalHeight || 512, nt = Fl / Ll, yt = ho(nt, 0.65, 1.45), gt = jl % 6 * dl, Ut = Math.floor(jl / 6) * ql;
        Cl.fillStyle = X, Cl.fillRect(gt, Ut, dl, ql);
        const ft = dl - 2 * Jl, Qt = ql - 2 * Jl;
        let wl = ft, Wl = wl / yt;
        Wl > Qt && (Wl = Qt, wl = Wl * yt);
        const kt = gt + (dl - wl) / 2, ce = Ut + (ql - Wl) / 2, Vt = C / 100 * Math.min(wl, Wl), it = wl - 2 * Vt, ml = Wl - 2 * Vt, El = Math.max(it / Fl, ml / Ll), et = ho(x[jl].offsetY / 250, -1, 1), Ml = 1 + Qy * Math.abs(et), At = it / El / Ml, Be = ml / El / Ml;
        try {
          Cl.drawImage(tt.img, (Fl - At) / 2, (Ll - Be) * (0.5 - 0.5 * et), At, Be, kt + Vt, ce + Vt, it, ml);
        } catch {
          return null;
        }
        return w = !0, { a: yt, uv: [(kt + 1) / jt, (ce + 1) / jt, (kt + wl - 1) / jt, (ce + Wl - 1) / jt] };
      }), w)
        try {
          Pl(mt, Z, !0);
        } catch {
          yl = yl.map(() => null);
        }
    };
    let Lt = "", ie = 0;
    const we = (x, X) => {
      const C = xy(Math.round(X.seed)), I = Ee.map((w, nl) => nl);
      for (let w = I.length - 1; w > 0; w--) {
        const nl = Math.floor(C() * (w + 1)), jl = I[w];
        I[w] = I[nl], I[nl] = jl;
      }
      const Nl = Math.sqrt(4 * Math.PI / x), Cl = Math.sqrt(64 / x) * (X.cardSize / 100), dl = new Float32Array(x * 14);
      for (let w = 0; w < x; w++) {
        const nl = 1 - 2 * (w + 0.5) / x, jl = Math.sqrt(Math.max(0, 1 - nl * nl)), tt = w * Hy;
        let Fl = jl * Math.cos(tt), Ll = nl, nt = jl * Math.sin(tt), yt = nt, gt = 0, Ut = -Fl;
        const ft = Math.hypot(yt, gt, Ut) || 1;
        yt /= ft, Ut /= ft;
        const Qt = Ll * Ut - nt * gt, wl = nt * yt - Fl * Ut, Wl = Fl * gt - Ll * yt, kt = X.jitter / 100 * Nl, ce = (C() * 2 - 1) * kt, Vt = (C() * 2 - 1) * kt;
        Fl += yt * ce + Qt * Vt, Ll += gt * ce + wl * Vt, nt += Ut * ce + Wl * Vt;
        const it = Math.hypot(Fl, Ll, nt) || 1;
        Fl /= it, Ll /= it, nt /= it;
        let ml = -Fl * Ll, El = 1 - Ll * Ll, et = -nt * Ll, Ml = Math.hypot(ml, El, et);
        Ml < 1e-4 && (ml = 0, El = 0, et = 1, Ml = 1), ml /= Ml, El /= Ml, et /= Ml;
        const At = El * nt - et * Ll, Be = et * Fl - ml * nt, Su = ml * Ll - El * Fl, xe = (C() * 2 - 1) * X.roll * yn, be = Math.cos(xe), _e = Math.sin(xe), ke = At * be + ml * _e, Eu = Be * be + El * _e, Pu = Su * be + et * _e, Tu = ml * be - At * _e, ct = El * be - Be * _e, gf = et * be - Su * _e, En = Math.min(X.cardMin, X.cardMax), hf = Math.max(X.cardMin, X.cardMax), oe = (En + (hf - En) * C()) / 100 * Cl, Pe = yl.length ? yl[w % yl.length] : null, la = Pe || Ee[I[w % Ee.length]], ta = la.a, Ra = ta >= 1 ? oe : oe * ta, Tn = ta >= 1 ? oe / ta : oe, sl = 1 + 3e-3 * (w % 4), bt = w * 14;
        dl[bt] = Fl * sl, dl[bt + 1] = Ll * sl, dl[bt + 2] = nt * sl, dl[bt + 3] = ke * Ra / 2, dl[bt + 4] = Eu * Ra / 2, dl[bt + 5] = Pu * Ra / 2, dl[bt + 6] = Tu * Tn / 2, dl[bt + 7] = ct * Tn / 2, dl[bt + 8] = gf * Tn / 2, dl[bt + 9] = la.uv[0], dl[bt + 10] = la.uv[1], dl[bt + 11] = la.uv[2], dl[bt + 12] = la.uv[3], dl[bt + 13] = Pe ? 1 : 0;
      }
      const ql = Array.from({ length: x }, (w, nl) => nl).sort((w, nl) => w % 4 - nl % 4 || w - nl), Jl = new Float32Array(dl.length);
      for (let w = 0; w < x; w++) Jl.set(dl.subarray(ql[w] * 14, ql[w] * 14 + 14), w * 14);
      d.bindBuffer(d.ARRAY_BUFFER, Vl), d.bufferData(d.ARRAY_BUFFER, Jl, d.STATIC_DRAW), ie = x;
    }, y = document.createElement("canvas");
    let D = "", q = { w: 0, h: 0 }, G = 0;
    const $ = document.fonts, ol = () => {
      G++;
    };
    (Sn = $ == null ? void 0 : $.addEventListener) == null || Sn.call($, "loadingdone", ol), (yf = (Da = $ == null ? void 0 : $.ready) == null ? void 0 : Da.then) == null || yf.call(Da, ol);
    const gl = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null, p = vf && performance.now() - vf.at < 1500 ? vf : null;
    vf = null;
    let J = p ? p.theta : 0, It = !1, $u = 0, Ce = 0, xt = 0;
    const Ol = p ? p.rot.slice() : [1, 0, 0, 0, 1, 0, 0, 0, 1];
    let ll = p ? p.vx : 0, pl = p ? p.vy : 0;
    const Gl = [1, 0, 0, 0, 1, 0, 0, 0, 1], Te = (x, X, C) => {
      if (!C) return;
      let I = Gl[0] * x + Gl[3] * X, Nl = Gl[1] * x + Gl[4] * X, Cl = Gl[2] * x + Gl[5] * X;
      const dl = Math.sqrt(I * I + Nl * Nl + Cl * Cl) || 1;
      I /= dl, Nl /= dl, Cl /= dl;
      const ql = Math.cos(C), Jl = Math.sin(C), w = 1 - ql, nl = w * I * I + ql, jl = w * I * Nl - Jl * Cl, tt = w * I * Cl + Jl * Nl, Fl = w * I * Nl + Jl * Cl, Ll = w * Nl * Nl + ql, nt = w * Nl * Cl - Jl * I, yt = w * I * Cl - Jl * Nl, gt = w * Nl * Cl + Jl * I, Ut = w * Cl * Cl + ql;
      for (let ft = 0; ft < 3; ft++) {
        const Qt = Ol[ft], wl = Ol[3 + ft], Wl = Ol[6 + ft];
        Ol[ft] = nl * Qt + jl * wl + tt * Wl, Ol[3 + ft] = Fl * Qt + Ll * wl + nt * Wl, Ol[6 + ft] = yt * Qt + gt * wl + Ut * Wl;
      }
    };
    let mu = !1, We = !1, $e = 0, ba = 0, yu = 0, Iu = 0, gn = 300;
    const Ae = () => ({ ...Xi, ...V.current.advanced ?? {} }), _a = (x) => {
      if (x.target !== L || mu || x.pointerType === "touch") return;
      const X = L.offsetWidth || 1, C = L.offsetHeight || 1;
      $e = x.offsetX / X * 2 - 1, ba = x.offsetY / C * 2 - 1, We = !0;
    }, za = () => {
      We = !1;
    }, hn = (x) => {
      const X = Ae(), C = performance.now(), I = x.clientX - $u, Nl = x.clientY - Ce;
      $u = x.clientX, Ce = x.clientY;
      const Cl = 1 / Math.max(50, gn) * (X.dragStrength / 50) * (X.hover / 50), dl = Nl * Cl, ql = I * Cl;
      Te(dl, ql, Math.sqrt(dl * dl + ql * ql));
      const Jl = Math.max(8e-3, (C - xt) / 1e3);
      xt = C, ll = ll * 0.6 + dl / Jl * 0.4, pl = pl * 0.6 + ql / Jl * 0.4;
      const w = Math.sqrt(ll * ll + pl * pl);
      w > 6 && (ll *= 6 / w, pl *= 6 / w);
    }, Ie = () => {
      It = !1, window.removeEventListener("pointermove", hn), window.removeEventListener("pointerup", Ie), window.removeEventListener("pointercancel", Ie), performance.now() - xt > 120 && (ll = pl = 0);
    }, Ue = () => {
      mu = !1, window.removeEventListener("pointerup", Ue), window.removeEventListener("pointercancel", Ue);
    }, Oa = (x) => {
      Ae().hover <= 0 || (mu = !0, window.addEventListener("pointerup", Ue), window.addEventListener("pointercancel", Ue), It = !0, $u = x.clientX, Ce = x.clientY, xt = performance.now(), ll = pl = 0, window.addEventListener("pointermove", hn), window.addEventListener("pointerup", Ie), window.addEventListener("pointercancel", Ie));
    };
    W.addEventListener("pointermove", _a), W.addEventListener("pointerleave", za), W.addEventListener("pointerdown", Oa);
    let He = W.offsetWidth, pe = W.offsetHeight;
    const df = new ResizeObserver(() => {
      He = W.offsetWidth, pe = W.offsetHeight;
    });
    df.observe(W), d.useProgram(ul), d.uniform1i(Hl.art, 0), d.uniform1i(Hl.up, 1), d.useProgram(Yl), d.uniform1i(cl.tex, 2);
    const Ct = (x) => {
      const X = V.current, C = { ...Xi, ...X.advanced ?? {} };
      if (!He || !pe) return;
      const I = Math.min(2, window.devicePixelRatio || 1), Nl = Math.max(1, Math.round(He * I)), Cl = Math.max(1, Math.round(pe * I));
      (L.width !== Nl || L.height !== Cl) && (L.width = Nl, L.height = Cl), Sl(Vy(X.images ?? Ny), C.groundColor, C.imagePad);
      const dl = ho(Math.round(X.count ?? 72), 4, 200), ql = [dl, C.seed, C.cardSize, C.cardMin, C.cardMax, C.jitter, C.roll, K].join("|");
      ql !== Lt && (Lt = ql, we(dl, C));
      const Jl = X.speed ?? 50, w = gl && gl.matches ? 0 : C.spinRate * yn * (Jl / 50);
      if (J += w * x, !It && (ll || pl)) {
        const Ml = Math.exp(-(0.5 + C.damping / 100 * 6) * x);
        ll *= Ml, pl *= Ml, Math.abs(ll) + Math.abs(pl) < 1e-4 && (ll = pl = 0), Te(ll * x, pl * x, Math.sqrt(ll * ll + pl * pl) * x);
      }
      const nl = C.hover / 50, jl = We ? $e * C.hoverTilt * yn * nl : 0, tt = We ? ba * C.hoverTilt * yn * nl * 0.3 : 0, Fl = 1 - Math.exp(-x * (1 + C.hoverEase / 100 * 12));
      yu += (jl - yu) * Fl, Iu += (tt - Iu) * Fl;
      const Ll = C.startAngle * yn + J + yu, nt = -C.tilt * yn + Iu, yt = Math.cos(Ll), gt = Math.sin(Ll), Ut = Math.cos(nt), ft = Math.sin(nt);
      Gl[0] = yt, Gl[1] = 0, Gl[2] = gt, Gl[3] = ft * gt, Gl[4] = Ut, Gl[5] = -ft * yt, Gl[6] = -Ut * gt, Gl[7] = ft, Gl[8] = Ut * yt;
      const Qt = new Float32Array(9);
      for (let Ml = 0; Ml < 3; Ml++)
        for (let At = 0; At < 3; At++)
          Qt[At * 3 + Ml] = Gl[Ml * 3] * Ol[At] + Gl[Ml * 3 + 1] * Ol[3 + At] + Gl[Ml * 3 + 2] * Ol[6 + At];
      const wl = Math.max(1.5, C.distance / 10), Wl = Math.min(pe * 0.425, He * 0.45) * ((X.scale ?? 100) / 100);
      gn = Wl;
      const kt = Wl / (pe / 2) * Math.sqrt(wl * wl - 1), ce = kt * pe / He, Vt = C.offsetX / 50, it = -C.offsetY / 50, ml = Math.max(0.05, wl - 1.6), El = wl + 1.6;
      d.viewport(0, 0, Nl, Cl), d.clearColor(0, 0, 0, 0), d.clear(d.COLOR_BUFFER_BIT | d.DEPTH_BUFFER_BIT), d.enable(d.DEPTH_TEST), d.depthFunc(d.LESS), d.depthMask(!0), d.disable(d.BLEND), d.disable(d.CULL_FACE), d.useProgram(ul), d.uniformMatrix3fv(Hl.rot, !1, Qt), d.uniform1f(Hl.dist, wl), d.uniform2f(Hl.f, ce, kt), d.uniform2f(Hl.off, Vt, it), d.uniform2f(Hl.nf, ml, El), d.uniform1f(Hl.bright, C.cardBrightness / 100), d.activeTexture(d.TEXTURE0), d.bindTexture(d.TEXTURE_2D, Zl), d.activeTexture(d.TEXTURE1), d.bindTexture(d.TEXTURE_2D, mt), d.depthFunc(d.ALWAYS), d.enable(d.BLEND), d.blendFunc(d.ONE, d.ONE_MINUS_SRC_ALPHA), d.bindVertexArray($t), d.drawArraysInstanced(d.TRIANGLE_STRIP, 0, 4, ie), d.disable(d.BLEND), d.depthFunc(d.LESS);
      const et = String(X.text ?? "GLOBE");
      if (X.showText !== !1 && et.trim().length) {
        const Ml = Gy(X.font), At = Ml.size * (Wl / 340), Be = String(X.textColor ?? "#A8A8A9"), Su = [et, Ml.family, Ml.weight, Ml.style, Ml.ls, Math.round(At * I), Be, C.sideColor, C.extrude, C.condense, G].join("|");
        Su !== D && (D = Su, q = Xy(y, et, Ml, At, Be, C.sideColor, C.extrude, C.condense, I), Pl(lt, y, !1));
        const xe = (El + ml) / (El - ml) - 2 * El * ml / ((El - ml) * wl);
        d.depthMask(!1), d.enable(d.BLEND), d.blendFunc(d.ONE, d.ONE_MINUS_SRC_ALPHA), d.useProgram(Yl), d.uniform2f(cl.center, Vt, it - C.textOffset / 100 * (Wl / (pe / 2))), d.uniform2f(cl.half, q.w / He, q.h / pe), d.uniform1f(cl.z, xe), d.uniform1f(cl.alpha, C.textOpacity / 100), d.activeTexture(d.TEXTURE2), d.bindTexture(d.TEXTURE_2D, lt), d.bindVertexArray(at), d.drawArrays(d.TRIANGLE_STRIP, 0, 4), d.depthMask(!0);
      }
      d.bindVertexArray(null);
    };
    let gu = 0, ku = 0, Ma = !0;
    const hu = (x) => {
      if (!Ma) {
        gu = 0;
        return;
      }
      gu = requestAnimationFrame(hu);
      const X = ku ? Math.min((x - ku) / 1e3, 1 / 20) : 0;
      ku = x, Ct(X);
    }, mf = new IntersectionObserver(([x]) => {
      Ma = x.isIntersecting, Ma && !gu && (ku = 0, gu = requestAnimationFrame(hu));
    });
    return mf.observe(W), Ct(0), gu = requestAnimationFrame(hu), () => {
      var x;
      vf = { theta: J, rot: Ol.slice(), vx: ll, vy: pl, at: performance.now() }, cancelAnimationFrame(gu), df.disconnect(), mf.disconnect(), W.removeEventListener("pointermove", _a), W.removeEventListener("pointerleave", za), W.removeEventListener("pointerdown", Oa), window.removeEventListener("pointermove", hn), window.removeEventListener("pointerup", Ie), window.removeEventListener("pointercancel", Ie), window.removeEventListener("pointerup", Ue), window.removeEventListener("pointercancel", Ue), (x = $ == null ? void 0 : $.removeEventListener) == null || x.call($, "loadingdone", ol), d.deleteTexture(Zl), d.deleteTexture(mt), d.deleteTexture(lt), d.deleteBuffer(kl), d.deleteBuffer(Vl), d.deleteVertexArray($t), d.deleteVertexArray(at), d.deleteProgram(ul), d.deleteProgram(Yl);
    };
  }, []), /* @__PURE__ */ Wt.jsxs(
    "div",
    {
      ref: O,
      style: {
        position: "relative",
        width: "100%",
        height: "100%",
        minWidth: 1200,
        minHeight: 800,
        overflow: "hidden",
        background: r,
        // both axes drag the globe, so the browser takes no pan here
        touchAction: "none",
        userSelect: "none",
        ...o
      },
      children: [
        /* @__PURE__ */ Wt.jsx("canvas", { ref: M, style: { position: "absolute", inset: 0, width: "100%", height: "100%", display: "block" } }),
        s.vignette > 0 && /* @__PURE__ */ Wt.jsx(
          "div",
          {
            style: {
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,${s.vignette / 100 * 0.85}) 100%)`
            }
          }
        ),
        s.grain > 0 && /* @__PURE__ */ Wt.jsx(
          "div",
          {
            style: {
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              backgroundImage: py,
              backgroundSize: "160px 160px",
              opacity: s.grain / 100 * 0.3
            }
          }
        )
      ]
    }
  );
}
const $y = "originkit-photo-card-globe-root";
let wu = null;
function Iy() {
  try {
    return !!document.createElement("canvas").getContext("webgl2");
  } catch {
    return !1;
  }
}
function G1({ message: i }) {
  return /* @__PURE__ */ Wt.jsxs(
    "div",
    {
      role: "status",
      "data-testid": "atlas-globe-fallback",
      style: {
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: "12px",
        padding: "24px",
        textAlign: "center",
        color: "rgba(255,255,255,0.72)",
        background: "radial-gradient(circle at 50% 50%, rgba(16,185,129,0.12), rgba(6,6,10,0.98) 65%)"
      },
      children: [
        /* @__PURE__ */ Wt.jsx(
          "div",
          {
            style: {
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              fontSize: "11px",
              letterSpacing: "0.28em",
              color: "rgba(110,231,183,0.9)",
              textTransform: "uppercase"
            },
            children: "ATLAS · 3D VIEW UNAVAILABLE"
          }
        ),
        /* @__PURE__ */ Wt.jsx("div", { style: { fontSize: "14px", maxWidth: "420px", lineHeight: 1.5 }, children: i })
      ]
    }
  );
}
class ky extends Wu.Component {
  constructor(o) {
    super(o), this.state = { hasError: !1 };
  }
  static getDerivedStateFromError() {
    return { hasError: !0 };
  }
  componentDidCatch(o) {
    console.warn("[SonicDNA Atlas] PhotoCardGlobe failed to initialize:", o.message);
  }
  render() {
    return this.state.hasError ? /* @__PURE__ */ Wt.jsx(G1, { message: "Interactive WebGL globe could not initialize in this browser. Refresh or try a WebGL2-enabled browser." }) : this.props.children;
  }
}
function Py() {
  const [i, o] = Wu.useState(null);
  return Wu.useEffect(() => {
    o(Iy());
  }, []), i === null ? /* @__PURE__ */ Wt.jsx(
    "div",
    {
      role: "status",
      style: {
        width: "100%",
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
        fontSize: "11px",
        letterSpacing: "0.28em",
        color: "rgba(255,255,255,0.45)"
      },
      children: "INITIALIZING ATLAS…"
    }
  ) : i ? /* @__PURE__ */ Wt.jsx(ky, { children: /* @__PURE__ */ Wt.jsx(
    Wy,
    {
      count: 152,
      scale: 103,
      text: "ATLAS",
      background: "#00000000",
      style: {
        width: "100%",
        height: "100%",
        minWidth: 0,
        minHeight: 0
      }
    }
  ) }) : /* @__PURE__ */ Wt.jsx(G1, { message: "WebGL2 is unavailable in this browser or device, so the interactive 3D Atlas globe cannot render here." });
}
function q1() {
  const i = document.getElementById($y);
  i && (wu && (wu.unmount(), wu = null), wu = Ry.createRoot(i), wu.render(
    /* @__PURE__ */ Wt.jsx(Wu.StrictMode, { children: /* @__PURE__ */ Wt.jsx(Py, {}) })
  ));
}
document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", q1, { once: !0 }) : q1();
window.addEventListener("beforeunload", () => {
  wu && (wu.unmount(), wu = null);
});
