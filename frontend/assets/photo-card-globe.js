var so = { exports: {} }, of = {};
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
function Sy() {
  if (z1) return of;
  z1 = 1;
  var i = Symbol.for("react.transitional.element"), r = Symbol.for("react.fragment");
  function s(o, O, M) {
    var V = null;
    if (M !== void 0 && (V = "" + M), O.key !== void 0 && (V = "" + O.key), "key" in O) {
      M = {};
      for (var W in O)
        W !== "key" && (M[W] = O[W]);
    } else M = O;
    return O = M.ref, {
      $$typeof: i,
      type: o,
      key: V,
      ref: O !== void 0 ? O : null,
      props: M
    };
  }
  return of.Fragment = r, of.jsx = s, of.jsxs = s, of;
}
var O1;
function Ey() {
  return O1 || (O1 = 1, so.exports = Sy()), so.exports;
}
var dn = Ey(), ro = { exports: {} }, k = {};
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
function Ty() {
  if (M1) return k;
  M1 = 1;
  var i = Symbol.for("react.transitional.element"), r = Symbol.for("react.portal"), s = Symbol.for("react.fragment"), o = Symbol.for("react.strict_mode"), O = Symbol.for("react.profiler"), M = Symbol.for("react.consumer"), V = Symbol.for("react.context"), W = Symbol.for("react.forward_ref"), L = Symbol.for("react.suspense"), m = Symbol.for("react.memo"), U = Symbol.for("react.lazy"), b = Symbol.for("react.activity"), H = Symbol.for("react.view_transition"), el = Symbol.iterator;
  function xl(y) {
    return y === null || typeof y != "object" ? null : (y = el && y[el] || y["@@iterator"], typeof y == "function" ? y : null);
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
  function Wt() {
  }
  Wt.prototype = Vl.prototype;
  function Nt(y, D, q) {
    this.props = y, this.context = D, this.refs = kl, this.updater = q || Hl;
  }
  var Bt = Nt.prototype = new Wt();
  Bt.constructor = Nt, cl(Bt, Vl.prototype), Bt.isPureReactComponent = !0;
  var at = Array.isArray;
  function P() {
  }
  var Q = { H: null, A: null, T: null, S: null }, Pl = Object.prototype.hasOwnProperty;
  function Zl(y, D, q) {
    var X = q.ref;
    return {
      $$typeof: i,
      type: y,
      key: D,
      ref: X !== void 0 ? X : null,
      props: q
    };
  }
  function dt(y, D) {
    return Zl(y.type, D, y.props);
  }
  function lt(y) {
    return typeof y == "object" && y !== null && y.$$typeof === i;
  }
  function pt(y) {
    var D = { "=": "=0", ":": "=2" };
    return "$" + y.replace(/[=:]/g, function(q) {
      return D[q];
    });
  }
  var Su = /\/+/g;
  function Kl(y, D) {
    return typeof y == "object" && y !== null && y.key != null ? pt("" + y.key) : D.toString(36);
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
  function Z(y, D, q, X, $) {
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
            case r:
              gl = !0;
              break;
            case U:
              return gl = y._init, Z(
                gl(y._payload),
                D,
                q,
                X,
                $
              );
          }
      }
    if (gl)
      return $ = $(y), gl = X === "" ? "." + Kl(y, 0) : X, at($) ? (q = "", gl != null && (q = gl.replace(Su, "$&/") + "/"), Z($, D, q, "", function($t) {
        return $t;
      })) : $ != null && (lt($) && ($ = dt(
        $,
        q + ($.key == null || y && y.key === $.key ? "" : ("" + $.key).replace(
          Su,
          "$&/"
        ) + "/") + gl
      )), D.push($)), 1;
    gl = 0;
    var B = X === "" ? "." : X + ":";
    if (at(y))
      for (var J = 0; J < y.length; J++)
        X = y[J], ol = B + Kl(X, J), gl += Z(
          X,
          D,
          q,
          ol,
          $
        );
    else if (J = xl(y), typeof J == "function")
      for (y = J.call(y), J = 0; !(X = y.next()).done; )
        X = X.value, ol = B + Kl(X, J++), gl += Z(
          X,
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
          X,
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
    var X = [], $ = 0;
    return Z(y, X, "", "", function(ol) {
      return D.call(q, ol, $++);
    }), X;
  }
  function yl(y) {
    if (y._status === -1) {
      var D = y._result, q = D();
      q.then(
        function(X) {
          (y._status === 0 || y._status === -1) && (y._status = 1, y._result = X, q.status === void 0 && (q.status = "fulfilled", q.value = X));
        },
        function(X) {
          (y._status === 0 || y._status === -1) && (y._status = 2, y._result = X, q.status === void 0 && (q.status = "rejected", q.reason = X));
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
      var X = y(), $ = Q.S;
      $ !== null && $(q, X), typeof X == "object" && X !== null && typeof X.then == "function" && X.then(P, Sl);
    } catch (ol) {
      Sl(ol);
    } finally {
      D !== null && q.types !== null && (D.types = q.types), Q.T = D;
    }
  }
  function fu(y) {
    var D = Q.T;
    if (D !== null) {
      var q = D.types;
      q === null ? D.types = [y] : q.indexOf(y) === -1 && q.push(y);
    } else Lt(fu.bind(null, y));
  }
  var Fu = {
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
  return k.Activity = b, k.Children = Fu, k.Component = Vl, k.Fragment = s, k.Profiler = O, k.PureComponent = Nt, k.StrictMode = o, k.Suspense = L, k.ViewTransition = H, k.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE = Q, k.__COMPILER_RUNTIME = {
    __proto__: null,
    c: function(y) {
      return Q.H.useMemoCache(y);
    }
  }, k.addTransitionType = fu, k.cache = function(y) {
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
    var X = cl({}, y.props), $ = y.key;
    if (D != null)
      for (ol in D.key !== void 0 && ($ = "" + D.key), D)
        !Pl.call(D, ol) || ol === "key" || ol === "__self" || ol === "__source" || ol === "ref" && D.ref === void 0 || (X[ol] = D[ol]);
    var ol = arguments.length - 2;
    if (ol === 1) X.children = q;
    else if (1 < ol) {
      for (var gl = Array(ol), B = 0; B < ol; B++)
        gl[B] = arguments[B + 2];
      X.children = gl;
    }
    return Zl(y.type, $, X);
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
    var X, $ = {}, ol = null;
    if (D != null)
      for (X in D.key !== void 0 && (ol = "" + D.key), D)
        Pl.call(D, X) && X !== "key" && X !== "__self" && X !== "__source" && ($[X] = D[X]);
    var gl = arguments.length - 2;
    if (gl === 1) $.children = q;
    else if (1 < gl) {
      for (var B = Array(gl), J = 0; J < gl; J++)
        B[J] = arguments[J + 2];
      $.children = B;
    }
    if (y && y.defaultProps)
      for (X in gl = y.defaultProps, gl)
        $[X] === void 0 && ($[X] = gl[X]);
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
      $$typeof: m,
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
  return D1 || (D1 = 1, ro.exports = Ty()), ro.exports;
}
var vf = Eo(), vo = { exports: {} }, sf = {}, mo = { exports: {} }, yo = {};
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
function Ay() {
  return R1 || (R1 = 1, (function(i) {
    function r(N, Z) {
      var K = N.length;
      N.push(Z);
      l: for (; 0 < K; ) {
        var yl = K - 1 >>> 1, Sl = N[yl];
        if (0 < O(Sl, Z))
          N[yl] = Z, N[K] = Sl, K = yl;
        else break l;
      }
    }
    function s(N) {
      return N.length === 0 ? null : N[0];
    }
    function o(N) {
      if (N.length === 0) return null;
      var Z = N[0], K = N.pop();
      if (K !== Z) {
        N[0] = K;
        l: for (var yl = 0, Sl = N.length, Lt = Sl >>> 1; yl < Lt; ) {
          var fu = 2 * (yl + 1) - 1, Fu = N[fu], y = fu + 1, D = N[y];
          if (0 > O(Fu, K))
            y < Sl && 0 > O(D, Fu) ? (N[yl] = D, N[y] = K, yl = y) : (N[yl] = Fu, N[fu] = K, yl = fu);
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
    var L = [], m = [], U = 1, b = null, H = 3, el = !1, xl = !1, Hl = !1, cl = !1, kl = typeof setTimeout == "function" ? setTimeout : null, Vl = typeof clearTimeout == "function" ? clearTimeout : null, Wt = typeof setImmediate < "u" ? setImmediate : null;
    function Nt(N) {
      for (var Z = s(m); Z !== null; ) {
        if (Z.callback === null) o(m);
        else if (Z.startTime <= N)
          o(m), Z.sortIndex = Z.expirationTime, r(L, Z);
        else break;
        Z = s(m);
      }
    }
    function Bt(N) {
      if (Hl = !1, Nt(N), !xl)
        if (s(L) !== null)
          xl = !0, at || (at = !0, lt());
        else {
          var Z = s(m);
          Z !== null && Kl(Bt, Z.startTime - N);
        }
    }
    var at = !1, P = -1, Q = 5, Pl = -1;
    function Zl() {
      return cl ? !0 : !(i.unstable_now() - Pl < Q);
    }
    function dt() {
      if (cl = !1, at) {
        var N = i.unstable_now();
        Pl = N;
        var Z = !0;
        try {
          l: {
            xl = !1, Hl && (Hl = !1, Vl(P), P = -1), el = !0;
            var K = H;
            try {
              t: {
                for (Nt(N), b = s(L); b !== null && !(b.expirationTime > N && Zl()); ) {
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
                    b === s(L) && o(L), Nt(N);
                  } else o(L);
                  b = s(L);
                }
                if (b !== null) Z = !0;
                else {
                  var Lt = s(m);
                  Lt !== null && Kl(
                    Bt,
                    Lt.startTime - N
                  ), Z = !1;
                }
              }
              break l;
            } finally {
              b = null, H = K, el = !1;
            }
            Z = void 0;
          }
        } finally {
          Z ? lt() : at = !1;
        }
      }
    }
    var lt;
    if (typeof Wt == "function")
      lt = function() {
        Wt(dt);
      };
    else if (typeof MessageChannel < "u") {
      var pt = new MessageChannel(), Su = pt.port2;
      pt.port1.onmessage = dt, lt = function() {
        Su.postMessage(null);
      };
    } else
      lt = function() {
        kl(dt, 0);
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
      }, K > yl ? (N.sortIndex = K, r(m, N), s(L) === null && N === s(m) && (Hl ? (Vl(P), P = -1) : Hl = !0, Kl(Bt, K - yl))) : (N.sortIndex = Sl, r(L, N), xl || el || (xl = !0, at || (at = !0, lt()))), N;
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
function by() {
  return N1 || (N1 = 1, mo.exports = Ay()), mo.exports;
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
function _y() {
  if (C1) return Rt;
  C1 = 1;
  var i = Eo();
  function r(U) {
    var b = "https://react.dev/errors/" + U;
    if (1 < arguments.length) {
      b += "?args[]=" + encodeURIComponent(arguments[1]);
      for (var H = 2; H < arguments.length; H++)
        b += "&args[]=" + encodeURIComponent(arguments[H]);
    }
    return "Minified React error #" + U + "; visit " + b + " for the full message or use the non-minified dev environment for full errors and additional helpful warnings.";
  }
  function s() {
  }
  var o = {
    d: {
      f: s,
      r: function() {
        throw Error(r(522));
      },
      D: s,
      C: s,
      L: s,
      m: s,
      X: s,
      S: s,
      M: s
    },
    p: 0,
    findDOMNode: null
  }, O = Symbol.for("react.portal"), M = Symbol.for("react.recoverable"), V = Symbol.for("react.optimistic_key");
  function W(U, b, H) {
    var el = 3 < arguments.length && arguments[3] !== void 0 ? arguments[3] : null;
    return {
      $$typeof: O,
      key: el == null ? null : el === V ? V : "" + el,
      children: U,
      containerInfo: b,
      implementation: H
    };
  }
  var L = i.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE;
  function m(U, b) {
    if (U === "font") return "";
    if (typeof b == "string")
      return b === "use-credentials" ? b : "";
  }
  return Rt.__DOM_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE = o, Rt.browser = function(U) {
    return { $$typeof: M, _reason: U };
  }, Rt.createPortal = function(U, b) {
    var H = 2 < arguments.length && arguments[2] !== void 0 ? arguments[2] : null;
    if (!b || b.nodeType !== 1 && b.nodeType !== 9 && b.nodeType !== 11)
      throw Error(r(299));
    return W(U, b, null, H);
  }, Rt.flushSync = function(U) {
    var b = L.T, H = o.p;
    try {
      if (L.T = null, o.p = 2, U) return U();
    } finally {
      L.T = b, o.p = H, o.d.f();
    }
  }, Rt.preconnect = function(U, b) {
    typeof U == "string" && (b ? (b = b.crossOrigin, b = typeof b == "string" ? b === "use-credentials" ? b : "" : void 0) : b = null, o.d.C(U, b));
  }, Rt.prefetchDNS = function(U) {
    typeof U == "string" && o.d.D(U);
  }, Rt.preinit = function(U, b) {
    if (typeof U == "string" && b && typeof b.as == "string") {
      var H = b.as, el = m(H, b.crossOrigin), xl = typeof b.integrity == "string" ? b.integrity : void 0, Hl = typeof b.fetchPriority == "string" ? b.fetchPriority : void 0;
      H === "style" ? o.d.S(
        U,
        typeof b.precedence == "string" ? b.precedence : void 0,
        {
          crossOrigin: el,
          integrity: xl,
          fetchPriority: Hl
        }
      ) : H === "script" && o.d.X(U, {
        crossOrigin: el,
        integrity: xl,
        fetchPriority: Hl,
        nonce: typeof b.nonce == "string" ? b.nonce : void 0
      });
    }
  }, Rt.preinitModule = function(U, b) {
    if (typeof U == "string")
      if (typeof b == "object" && b !== null) {
        if (b.as == null || b.as === "script") {
          var H = m(
            b.as,
            b.crossOrigin
          );
          o.d.M(U, {
            crossOrigin: H,
            integrity: typeof b.integrity == "string" ? b.integrity : void 0,
            nonce: typeof b.nonce == "string" ? b.nonce : void 0,
            fetchPriority: typeof b.fetchPriority == "string" ? b.fetchPriority : void 0
          });
        }
      } else b == null && o.d.M(U);
  }, Rt.preload = function(U, b) {
    if (typeof U == "string" && typeof b == "object" && b !== null && typeof b.as == "string") {
      var H = b.as, el = m(H, b.crossOrigin);
      o.d.L(U, H, {
        crossOrigin: el,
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
        var H = m(b.as, b.crossOrigin);
        o.d.m(U, {
          as: typeof b.as == "string" && b.as !== "script" ? b.as : void 0,
          crossOrigin: H,
          integrity: typeof b.integrity == "string" ? b.integrity : void 0,
          nonce: typeof b.nonce == "string" ? b.nonce : void 0,
          fetchPriority: typeof b.fetchPriority == "string" ? b.fetchPriority : void 0
        });
      } else o.d.m(U);
  }, Rt.requestFormReset = function(U) {
    o.d.r(U);
  }, Rt.unstable_batchedUpdates = function(U, b) {
    return U(b);
  }, Rt.useFormState = function(U, b, H) {
    return L.H.useFormState(U, b, H);
  }, Rt.useFormStatus = function() {
    return L.H.useHostTransitionStatus();
  }, Rt.version = "19.3.1", Rt;
}
var U1;
function zy() {
  if (U1) return go.exports;
  U1 = 1;
  function i() {
    if (!(typeof __REACT_DEVTOOLS_GLOBAL_HOOK__ > "u" || typeof __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE != "function"))
      try {
        __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE(i);
      } catch (r) {
        console.error(r);
      }
  }
  return i(), go.exports = _y(), go.exports;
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
function Oy() {
  if (H1) return sf;
  H1 = 1;
  var i = by(), r = Eo(), s = zy();
  function o(l) {
    var t = "https://react.dev/errors/" + l;
    if (1 < arguments.length) {
      t += "?args[]=" + encodeURIComponent(arguments[1]);
      for (var u = 2; u < arguments.length; u++)
        t += "&args[]=" + encodeURIComponent(arguments[u]);
    }
    return "Minified React error #" + l + "; visit " + t + " for the full message or use the non-minified dev environment for full errors and additional helpful warnings.";
  }
  function O(l) {
    return !(!l || l.nodeType !== 1 && l.nodeType !== 9 && l.nodeType !== 11);
  }
  function M(l) {
    for (var t = l, u = t; u && !u.alternate; )
      t = u, (t.flags & 4098) !== 0 && (l = t.return), u = t.return;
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
      throw Error(o(188));
  }
  function m(l) {
    var t = l.alternate;
    if (!t) {
      if (t = M(l), t === null) throw Error(o(188));
      return t !== l ? null : l;
    }
    for (var u = l, e = t; ; ) {
      var a = u.return;
      if (a === null) break;
      var n = a.alternate;
      if (n === null) {
        if (e = a.return, e !== null) {
          u = e;
          continue;
        }
        break;
      }
      if (a.child === n.child) {
        for (n = a.child; n; ) {
          if (n === u) return L(a), l;
          if (n === e) return L(a), t;
          n = n.sibling;
        }
        throw Error(o(188));
      }
      if (u.return !== e.return) u = a, e = n;
      else {
        for (var f = !1, c = a.child; c; ) {
          if (c === u) {
            f = !0, u = a, e = n;
            break;
          }
          if (c === e) {
            f = !0, e = a, u = n;
            break;
          }
          c = c.sibling;
        }
        if (!f) {
          for (c = n.child; c; ) {
            if (c === u) {
              f = !0, u = n, e = a;
              break;
            }
            if (c === e) {
              f = !0, e = n, u = a;
              break;
            }
            c = c.sibling;
          }
          if (!f) throw Error(o(189));
        }
      }
      if (u.alternate !== e) throw Error(o(190));
    }
    if (u.tag !== 3) throw Error(o(188));
    return u.stateNode.current === u ? l : t;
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
  function b(l, t, u, e, a, n) {
    for (; l !== null; ) {
      if ((l.tag === 5 || l.tag === 27 || l.tag === 6) && u(l, e, a, n) || (l.tag !== 22 || l.memoizedState === null) && (t || l.tag !== 5 && l.tag !== 27) && b(
        l.child,
        t,
        u,
        e,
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
  function el(l) {
    var t = !1;
    for (l = l.return; l !== null && (l.tag === 4 && (t = !0), !(l.tag === 3 || l.tag === 5 || l.tag === 27)); )
      l = l.return;
    return t;
  }
  function xl(l) {
    var t = [null, null], u = H(l);
    return u === null || Hl(
      t,
      l,
      u.child,
      { foundSelf: !1 }
    ), t;
  }
  function Hl(l, t, u, e) {
    for (; u !== null; ) {
      if (u === t) e.foundSelf = !0;
      else if (u.tag === 5 || u.tag === 27 || u.tag === 6) {
        if (e.foundSelf) return l[1] = u, !0;
        l[0] = u;
      } else if ((u.tag !== 22 || u.memoizedState === null) && Hl(
        l,
        t,
        u.child,
        e
      ))
        return !0;
      u = u.sibling;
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
        throw Error(o(559));
    }
  }
  var kl = null, Vl = null;
  function Wt(l, t, u) {
    return l === u ? !0 : l === t ? (kl = l, !0) : !1;
  }
  function Nt(l, t, u) {
    return l === u ? (Vl = l, !1) : l === t ? (Vl !== null && (kl = l), !0) : !1;
  }
  function Bt(l) {
    if (l === null) return null;
    do
      l = l === null ? null : l.return;
    while (l && l.tag !== 5 && l.tag !== 27 && l.tag !== 3);
    return l || null;
  }
  function at(l, t, u) {
    for (var e = 0, a = l; a; a = u(a)) e++;
    a = 0;
    for (var n = t; n; n = u(n)) a++;
    for (; 0 < e - a; ) l = u(l), e--;
    for (; 0 < a - e; ) t = u(t), a--;
    for (; e--; ) {
      if (l === t || t !== null && l === t.alternate)
        return l;
      l = u(l), t = u(t);
    }
    return null;
  }
  var P = Object.assign, Q = Symbol.for("react.element"), Pl = Symbol.for("react.transitional.element"), Zl = Symbol.for("react.portal"), dt = Symbol.for("react.fragment"), lt = Symbol.for("react.strict_mode"), pt = Symbol.for("react.profiler"), Su = Symbol.for("react.consumer"), Kl = Symbol.for("react.context"), N = Symbol.for("react.forward_ref"), Z = Symbol.for("react.suspense"), K = Symbol.for("react.suspense_list"), yl = Symbol.for("react.memo"), Sl = Symbol.for("react.lazy"), Lt = Symbol.for("react.activity"), fu = Symbol.for("react.legacy_hidden"), Fu = Symbol.for("react.memo_cache_sentinel"), y = Symbol.for("react.view_transition"), D = Symbol.for("react.recoverable"), q = Symbol.iterator;
  function X(l) {
    return l === null || typeof l != "object" ? null : (l = q && l[q] || l["@@iterator"], typeof l == "function" ? l : null);
  }
  var $ = Symbol.for("react.client.reference");
  function ol(l) {
    if (l == null) return null;
    if (typeof l == "function")
      return l.$$typeof === $ ? null : l.displayName || l.name || null;
    if (typeof l == "string") return l;
    switch (l) {
      case dt:
        return "Fragment";
      case pt:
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
        case Su:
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
  var gl = Array.isArray, B = r.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE, J = s.__DOM_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE, $t = {
    pending: !1,
    data: null,
    method: null,
    action: null
  }, we = [], Nu = -1;
  function Yt(l) {
    return { current: l };
  }
  function Ol(l) {
    0 > Nu || (l.current = we[Nu], we[Nu] = null, Nu--);
  }
  function ll(l, t) {
    Nu++, we[Nu] = l.current, l.current = t;
  }
  var Bl = Yt(null), Xl = Yt(null), Eu = Yt(null), me = Yt(null);
  function wu(l, t) {
    switch (ll(Eu, t), ll(Xl, l), ll(Bl, null), t.nodeType) {
      case 9:
      case 11:
        l = (l = t.documentElement) && (l = l.namespaceURI) ? Bv(l) : 0;
        break;
      default:
        if (l = t.tagName, t = t.namespaceURI)
          t = Bv(t), l = pv(t, l);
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
    Ol(Bl), ll(Bl, l);
  }
  function Wu() {
    Ol(Bl), Ol(Xl), Ol(Eu);
  }
  function Ta(l) {
    var t = l.memoizedState;
    t !== null && (sn._currentValue = t.memoizedState, ll(me, l)), t = Bl.current;
    var u = pv(t, l.type);
    t !== u && (ll(Xl, l), ll(Bl, u));
  }
  function de(l) {
    Xl.current === l && (Ol(Bl), Ol(Xl)), me.current === l && (Ol(me), sn._currentValue = $t);
  }
  var We, yn;
  function Tu(l) {
    if (We === void 0)
      try {
        throw Error();
      } catch (u) {
        var t = u.stack.trim().match(/\n( *(at )?)/);
        We = t && t[1] || "", yn = -1 < u.stack.indexOf(`
    at`) ? " (<anonymous>)" : -1 < u.stack.indexOf("@") ? "@unknown:0:0" : "";
      }
    return `
` + We + l + yn;
  }
  var Aa = !1;
  function ba(l, t) {
    if (!l || Aa) return "";
    Aa = !0;
    var u = Error.prepareStackTrace;
    Error.prepareStackTrace = void 0;
    try {
      var e = {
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
      e.DetermineComponentFrameRoot.displayName = "DetermineComponentFrameRoot";
      var a = Object.getOwnPropertyDescriptor(
        e.DetermineComponentFrameRoot,
        "name"
      );
      a && a.configurable && Object.defineProperty(
        e.DetermineComponentFrameRoot,
        "name",
        { value: "DetermineComponentFrameRoot" }
      );
      var n = e.DetermineComponentFrameRoot(), f = n[0], c = n[1];
      if (f && c) {
        var v = f.split(`
`), S = c.split(`
`);
        for (a = e = 0; e < v.length && !v[e].includes("DetermineComponentFrameRoot"); )
          e++;
        for (; a < S.length && !S[a].includes(
          "DetermineComponentFrameRoot"
        ); )
          a++;
        if (e === v.length || a === S.length)
          for (e = v.length - 1, a = S.length - 1; 1 <= e && 0 <= a && v[e] !== S[a]; )
            a--;
        for (; 1 <= e && 0 <= a; e--, a--)
          if (v[e] !== S[a]) {
            if (e !== 1 || a !== 1)
              do
                if (e--, a--, 0 > a || v[e] !== S[a]) {
                  var A = `
` + v[e].replace(" at new ", " at ");
                  return l.displayName && A.includes("<anonymous>") && (A = A.replace("<anonymous>", l.displayName)), A;
                }
              while (1 <= e && 0 <= a);
            break;
          }
      }
    } finally {
      Aa = !1, Error.prepareStackTrace = u;
    }
    return (u = l ? l.displayName || l.name : "") ? Tu(u) : "";
  }
  function gn(l, t) {
    switch (l.tag) {
      case 26:
      case 27:
      case 5:
        return Tu(l.type);
      case 16:
        return Tu("Lazy");
      case 13:
        return l.child !== t && t !== null ? Tu("Suspense Fallback") : Tu("Suspense");
      case 19:
        return Tu("SuspenseList");
      case 0:
      case 15:
        return ba(l.type, !1);
      case 11:
        return ba(l.type.render, !1);
      case 1:
        return ba(l.type, !0);
      case 31:
        return Tu("Activity");
      case 30:
        return Tu("ViewTransition");
      default:
        return "";
    }
  }
  function $u(l) {
    try {
      var t = "", u = null;
      do
        t += gn(l, u), u = l, l = l.return;
      while (l);
      return t;
    } catch (e) {
      return `
Error generating stack: ` + e.message + `
` + e.stack;
    }
  }
  var Cu = Object.prototype.hasOwnProperty, _a = i.unstable_scheduleCallback, Uu = i.unstable_cancelCallback, Hu = i.unstable_shouldYield, mf = i.unstable_requestPaint, Ct = i.unstable_now, ye = i.unstable_getCurrentPriorityLevel, $e = i.unstable_ImmediatePriority, za = i.unstable_UserBlockingPriority, ge = i.unstable_NormalPriority, df = i.unstable_LowPriority, hn = i.unstable_IdlePriority, Oa = i.log, yf = i.unstable_setDisableYieldValue, Y = null, G = null;
  function C(l) {
    if (typeof Oa == "function" && yf(l), G && typeof G.setStrictMode == "function")
      try {
        G.setStrictMode(Y, l);
      } catch {
      }
  }
  var I = Math.clz32 ? Math.clz32 : ml, Nl = Math.log, Cl = Math.LN2;
  function ml(l) {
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
  function jl(l, t, u) {
    var e = l.pendingLanes;
    if (e === 0) return 0;
    var a = 0, n = l.suspendedLanes, f = l.pingedLanes;
    l = l.warmLanes;
    var c = e & 134217727;
    return c !== 0 ? (e = c & ~n, e !== 0 ? a = nl(e) : (f &= c, f !== 0 ? a = nl(f) : u || (u = c & ~l, u !== 0 && (a = nl(u))))) : (c = e & ~n, c !== 0 ? a = nl(c) : f !== 0 ? a = nl(f) : u || (u = e & ~l, u !== 0 && (a = nl(u)))), a === 0 ? 0 : t !== 0 && t !== a && (t & n) === 0 && (n = a & -a, u = t & -t, n >= u || n === 32 && (u & 4194048) !== 0) ? t : a;
  }
  function tt(l, t) {
    return (l.pendingLanes & ~(l.suspendedLanes & ~l.pingedLanes) & t) === 0;
  }
  function Fl(l, t) {
    (t & 8) !== 0 && (t |= t & 32);
    var u = l.entangledLanes;
    if (u !== 0)
      for (l = l.entanglements, u &= t; 0 < u; ) {
        var e = 31 - I(u), a = 1 << e;
        t |= l[e], u &= ~a;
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
    for (var t = [], u = 0; 31 > u; u++) t.push(l);
    return t;
  }
  function gt(l, t) {
    l.pendingLanes |= t, t !== 268435456 && (l.suspendedLanes = 0, l.pingedLanes = 0, l.warmLanes = 0);
  }
  function Ut(l, t, u, e, a, n) {
    var f = l.pendingLanes;
    l.pendingLanes = u, l.suspendedLanes = 0, l.pingedLanes = 0, l.warmLanes = 0, l.expiredLanes &= u, l.entangledLanes &= u, l.errorRecoveryDisabledLanes &= u, l.shellSuspendCounter = 0;
    var c = l.entanglements, v = l.expirationTimes, S = l.hiddenUpdates;
    for (u = f & ~u; 0 < u; ) {
      var A = 31 - I(u), z = 1 << A;
      c[A] = 0, v[A] = -1;
      var g = S[A];
      if (g !== null)
        for (S[A] = null, A = 0; A < g.length; A++) {
          var T = g[A];
          T !== null && (T.lane &= -536870913);
        }
      u &= ~z;
    }
    e !== 0 && ft(l, e, 0), n !== 0 && a === 0 && l.tag !== 0 && (l.suspendedLanes |= n & ~(f & ~t));
  }
  function ft(l, t, u) {
    l.pendingLanes |= t, l.suspendedLanes &= ~t;
    var e = 31 - I(t);
    l.entangledLanes |= t, l.entanglements[e] = l.entanglements[e] | 1073741824 | u & 261930;
  }
  function Qt(l, t) {
    var u = l.entangledLanes |= t;
    for (l = l.entanglements; u; ) {
      var e = 31 - I(u), a = 1 << e;
      a & t | l[e] & t && (l[e] |= t), u &= ~a;
    }
  }
  function wl(l, t) {
    var u = t & -t;
    return u = (u & 42) !== 0 ? 1 : Wl(u), (u & (l.suspendedLanes | t)) !== 0 ? 0 : u;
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
  function It(l) {
    return l &= -l, 2 < l ? 8 < l ? (l & 134217727) !== 0 ? 32 : 268435456 : 8 : 2;
  }
  function iu() {
    var l = J.p;
    return l !== 0 ? l : (l = window.event, l === void 0 ? 32 : h1(l.type));
  }
  function Vt(l, t) {
    var u = J.p;
    try {
      return J.p = l, t();
    } finally {
      J.p = u;
    }
  }
  var it = Math.random().toString(36).slice(2), dl = "__reactFiber$" + it, El = "__reactProps$" + it, ut = "__reactContainer$" + it, Ml = "__reactEvents$" + it, At = "__reactListeners$" + it, Bu = "__reactHandles$" + it, he = "__reactResources$" + it, pu = "__reactMarker$" + it, Au = "__reactLoad$" + it;
  function bu(l) {
    delete l[dl], delete l[El], delete l[At], delete l[Bu];
  }
  function Iu(l) {
    var t;
    if (t = l[dl]) return t;
    for (var u = l.parentNode; u; ) {
      if (t = u[ut] || u[dl]) {
        if (u = t.alternate, t.child !== null || u !== null && u.child !== null)
          for (l = Iv(l); l !== null; ) {
            if (u = l[dl]) return u;
            l = Iv(l);
          }
        return t;
      }
      l = u, u = l.parentNode;
    }
    return null;
  }
  function Se(l) {
    if (l = l[dl] || l[ut]) {
      var t = l.tag;
      if (t === 5 || t === 6 || t === 13 || t === 31 || t === 26 || t === 27 || t === 3)
        return l;
    }
    return null;
  }
  function Ie(l) {
    var t = l.tag;
    if (t === 5 || t === 26 || t === 27 || t === 6) return l.stateNode;
    throw Error(o(33));
  }
  function Ee(l) {
    var t = l[he];
    return t || (t = l[he] = { hoistableStyles: /* @__PURE__ */ new Map(), hoistableScripts: /* @__PURE__ */ new Map() }), t;
  }
  function ct(l) {
    l[pu] = !0;
  }
  function gf(l) {
    l[Au] = void 0;
  }
  var Sn = /* @__PURE__ */ new Set(), hf = {};
  function cu(l, t) {
    ku(l, t), ku(l + "Capture", t);
  }
  function ku(l, t) {
    for (hf[l] = t, l = 0; l < t.length; l++)
      Sn.add(t[l]);
  }
  var ke = RegExp(
    "^[:A-Z_a-z\\u00C0-\\u00D6\\u00D8-\\u00F6\\u00F8-\\u02FF\\u0370-\\u037D\\u037F-\\u1FFF\\u200C-\\u200D\\u2070-\\u218F\\u2C00-\\u2FEF\\u3001-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFFD][:A-Z_a-z\\u00C0-\\u00D6\\u00D8-\\u00F6\\u00F8-\\u02FF\\u0370-\\u037D\\u037F-\\u1FFF\\u200C-\\u200D\\u2070-\\u218F\\u2C00-\\u2FEF\\u3001-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFFD\\-.0-9\\u00B7\\u0300-\\u036F\\u203F-\\u2040]*$"
  ), Pe = {}, Ma = {};
  function En(l) {
    return Cu.call(Ma, l) ? !0 : Cu.call(Pe, l) ? !1 : ke.test(l) ? Ma[l] = !0 : (Pe[l] = !0, !1);
  }
  var sl = !1;
  function bt() {
    var l = sl;
    return sl = !1, l;
  }
  function Sf(l, t, u) {
    if (En(t))
      if (u === null) l.removeAttribute(t);
      else {
        switch (typeof u) {
          case "undefined":
          case "function":
          case "symbol":
            l.removeAttribute(t);
            return;
          case "boolean":
            var e = t.toLowerCase().slice(0, 5);
            if (e !== "data-" && e !== "aria-") {
              l.removeAttribute(t);
              return;
            }
        }
        l.setAttribute(t, u);
      }
  }
  function Ef(l, t, u) {
    if (u === null) l.removeAttribute(t);
    else {
      switch (typeof u) {
        case "undefined":
        case "function":
        case "symbol":
        case "boolean":
          l.removeAttribute(t);
          return;
      }
      l.setAttribute(t, u);
    }
  }
  function Pu(l, t, u, e) {
    if (e === null) l.removeAttribute(u);
    else {
      switch (typeof e) {
        case "undefined":
        case "function":
        case "symbol":
        case "boolean":
          l.removeAttribute(u);
          return;
      }
      l.setAttributeNS(t, u, e);
    }
  }
  function kt(l) {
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
  function X1(l, t, u) {
    var e = Object.getOwnPropertyDescriptor(
      l.constructor.prototype,
      t
    );
    if (!l.hasOwnProperty(t) && typeof e < "u" && typeof e.get == "function" && typeof e.set == "function") {
      var a = e.get, n = e.set;
      return Object.defineProperty(l, t, {
        configurable: !0,
        get: function() {
          return a.call(this);
        },
        set: function(f) {
          u = "" + f, n.call(this, f);
        }
      }), Object.defineProperty(l, t, {
        enumerable: e.enumerable
      }), {
        getValue: function() {
          return u;
        },
        setValue: function(f) {
          u = "" + f;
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
    var u = t.getValue(), e = "";
    return l && (e = To(l) ? l.checked ? "true" : "false" : l.value), l = e, l !== u ? (t.setValue(l), !0) : !1;
  }
  var G1 = /[\n"\\]/g;
  function ou(l) {
    return l.replace(
      G1,
      function(t) {
        return "\\" + t.charCodeAt(0).toString(16) + " ";
      }
    );
  }
  function Li(l, t, u, e, a, n, f, c) {
    l.name = "", f != null && typeof f != "function" && typeof f != "symbol" && typeof f != "boolean" ? l.type = f : l.removeAttribute("type"), t != null ? f === "number" ? (t === 0 && l.value === "" || l.value != t) && (l.value = "" + kt(t)) : l.value !== "" + kt(t) && (l.value = "" + kt(t)) : f !== "submit" && f !== "reset" || l.removeAttribute("value"), t != null ? f === "number" && l.value == t ? Qi(l, kt(l.value)) : Qi(l, kt(t)) : u != null ? Qi(l, kt(u)) : e != null && l.removeAttribute("value"), a == null && n != null && (l.defaultChecked = !!n), a != null && (l.checked = a && typeof a != "function" && typeof a != "symbol"), c != null && typeof c != "function" && typeof c != "symbol" && typeof c != "boolean" ? l.name = "" + kt(c) : l.removeAttribute("name");
  }
  function bo(l, t, u, e, a, n, f, c) {
    if (n != null && typeof n != "function" && typeof n != "symbol" && typeof n != "boolean" && (l.type = n), t != null || u != null) {
      if (!(n !== "submit" && n !== "reset" || t != null)) {
        ji(l);
        return;
      }
      u = u != null ? "" + kt(u) : "", t = t != null ? "" + kt(t) : u, c || t === l.value || (l.value = t), l.defaultValue = t;
    }
    e = e ?? a, e = typeof e != "function" && typeof e != "symbol" && !!e, l.checked = c ? l.checked : !!e, l.defaultChecked = !!e, f != null && typeof f != "function" && typeof f != "symbol" && typeof f != "boolean" && (l.name = f), ji(l);
  }
  function Qi(l, t) {
    l.defaultValue !== "" + t && (l.defaultValue = "" + t);
  }
  function Da(l, t, u, e) {
    if (l = l.options, t) {
      t = {};
      for (var a = 0; a < u.length; a++)
        t["$" + u[a]] = !0;
      for (u = 0; u < l.length; u++)
        a = t.hasOwnProperty("$" + l[u].value), l[u].selected !== a && (l[u].selected = a), a && e && (l[u].defaultSelected = !0);
    } else {
      for (u = "" + kt(u), t = null, a = 0; a < l.length; a++) {
        if (l[a].value === u) {
          l[a].selected = !0, e && (l[a].defaultSelected = !0);
          return;
        }
        t !== null || l[a].disabled || (t = l[a]);
      }
      t !== null && (t.selected = !0);
    }
  }
  function _o(l, t, u) {
    if (t != null && (t = "" + kt(t), t !== l.value && (l.value = t), u == null)) {
      l.defaultValue !== t && (l.defaultValue = t);
      return;
    }
    l.defaultValue = u != null ? "" + kt(u) : "";
  }
  function zo(l, t, u, e) {
    if (t == null) {
      if (e != null) {
        if (u != null) throw Error(o(92));
        if (gl(e)) {
          if (1 < e.length) throw Error(o(93));
          e = e[0];
        }
        u = e;
      }
      u == null && (u = ""), t = u;
    }
    u = kt(t), l.defaultValue = u, e = l.textContent, e === u && e !== "" && e !== null && (l.value = e), ji(l);
  }
  function Ra(l, t) {
    if (t) {
      var u = l.firstChild;
      if (u && u === l.lastChild && u.nodeType === 3) {
        u.nodeValue = t;
        return;
      }
    }
    l.textContent = t;
  }
  var j1 = new Set(
    "animationIterationCount aspectRatio borderImageOutset borderImageSlice borderImageWidth boxFlex boxFlexGroup boxOrdinalGroup columnCount columns flex flexGrow flexPositive flexShrink flexNegative flexOrder gridArea gridRow gridRowEnd gridRowSpan gridRowStart gridColumn gridColumnEnd gridColumnSpan gridColumnStart fontWeight lineClamp lineHeight opacity order orphans scale tabSize widows zIndex zoom fillOpacity floodOpacity stopOpacity strokeDasharray strokeDashoffset strokeMiterlimit strokeOpacity strokeWidth MozAnimationIterationCount MozBoxFlex MozBoxFlexGroup MozLineClamp msAnimationIterationCount msFlex msZoom msFlexGrow msFlexNegative msFlexOrder msFlexPositive msFlexShrink msGridColumn msGridColumnSpan msGridRow msGridRowSpan WebkitAnimationIterationCount WebkitBoxFlex WebKitBoxFlexGroup WebkitBoxOrdinalGroup WebkitColumnCount WebkitColumns WebkitFlex WebkitFlexGrow WebkitFlexPositive WebkitFlexShrink WebkitLineClamp".split(
      " "
    )
  );
  function Oo(l, t, u) {
    var e = t.indexOf("--") === 0;
    u == null || typeof u == "boolean" || u === "" ? e ? l.setProperty(t, "") : t === "float" ? l.cssFloat = "" : l[t] = "" : e ? l.setProperty(t, u) : typeof u != "number" || u === 0 || j1.has(t) ? t === "float" ? l.cssFloat = u : l[t] = ("" + u).trim() : l[t] = u + "px";
  }
  function Mo(l, t, u) {
    if (t != null && typeof t != "object")
      throw Error(o(62));
    if (l = l.style, u != null) {
      for (var e in u)
        !u.hasOwnProperty(e) || t != null && t.hasOwnProperty(e) || (e.indexOf("--") === 0 ? l.setProperty(e, "") : e === "float" ? l.cssFloat = "" : l[e] = "", sl = !0);
      for (var a in t)
        e = t[a], t.hasOwnProperty(a) && u[a] !== e && (Oo(l, a, e), sl = !0);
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
  var L1 = /* @__PURE__ */ new Map([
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
  ]), Q1 = /^[\u0000-\u001F ]*j[\r\n\t]*a[\r\n\t]*v[\r\n\t]*a[\r\n\t]*s[\r\n\t]*c[\r\n\t]*r[\r\n\t]*i[\r\n\t]*p[\r\n\t]*t[\r\n\t]*:/i;
  function Tf(l) {
    return Q1.test("" + l) ? "javascript:throw new Error('React has blocked a javascript: URL as a security precaution.')" : l;
  }
  function Yu() {
  }
  var Zi = null;
  function Ki(l) {
    return l = l.target || l.srcElement || window, l.correspondingUseElement && (l = l.correspondingUseElement), l.nodeType === 3 ? l.parentNode : l;
  }
  var Na = null, Ca = null;
  function Do(l) {
    var t = Se(l);
    if (t && (l = t.stateNode)) {
      var u = l[El] || null;
      l: switch (l = t.stateNode, t.type) {
        case "input":
          if (Li(
            l,
            u.value,
            u.defaultValue,
            u.defaultValue,
            u.checked,
            u.defaultChecked,
            u.type,
            u.name
          ), t = u.name, u.type === "radio" && t != null) {
            for (u = l; u.parentNode; ) u = u.parentNode;
            for (u = u.querySelectorAll(
              'input[name="' + ou(
                "" + t
              ) + '"][type="radio"]'
            ), t = 0; t < u.length; t++) {
              var e = u[t];
              if (e !== l && e.form === l.form) {
                var a = e[El] || null;
                if (!a) throw Error(o(90));
                Li(
                  e,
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
            for (t = 0; t < u.length; t++)
              e = u[t], e.form === l.form && Ao(e);
          }
          break l;
        case "textarea":
          _o(l, u.value, u.defaultValue);
          break l;
        case "select":
          t = u.value, t != null && Da(l, !!u.multiple, t, !1);
      }
    }
  }
  var Ji = !1;
  function Ro(l, t, u) {
    if (Ji) return l(t, u);
    Ji = !0;
    try {
      var e = l(t);
      return e;
    } finally {
      if (Ji = !1, (Na !== null || Ca !== null) && (Ti(), Na && (t = Na, l = Ca, Ca = Na = null, Do(t), l)))
        for (t = 0; t < l.length; t++) Do(l[t]);
    }
  }
  function Tn(l, t) {
    var u = l.stateNode;
    if (u === null) return null;
    var e = u[El] || null;
    if (e === null) return null;
    u = e[t];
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
        (e = !e.disabled) || (l = l.type, e = !(l === "button" || l === "input" || l === "select" || l === "textarea")), l = !e;
        break l;
      default:
        l = !1;
    }
    if (l) return null;
    if (u && typeof u != "function")
      throw Error(
        o(231, t, typeof u)
      );
    return u;
  }
  var le = !(typeof window > "u" || typeof window.document > "u" || typeof window.document.createElement > "u"), Fi = !1;
  if (le)
    try {
      var An = {};
      Object.defineProperty(An, "passive", {
        get: function() {
          Fi = !0;
        }
      }), window.addEventListener("test", An, An), window.removeEventListener("test", An, An);
    } catch {
      Fi = !1;
    }
  var Te = null, wi = null, Af = null;
  function No() {
    if (Af) return Af;
    var l, t = wi, u = t.length, e, a = "value" in Te ? Te.value : Te.textContent, n = a.length;
    for (l = 0; l < u && t[l] === a[l]; l++) ;
    var f = u - l;
    for (e = 1; e <= f && t[u - e] === a[n - e]; e++) ;
    return Af = a.slice(l, 1 < e ? 1 - e : void 0);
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
  function xt(l) {
    function t(u, e, a, n, f) {
      this._reactName = u, this._targetInst = a, this.type = e, this.nativeEvent = n, this.target = f, this.currentTarget = null;
      for (var c in l)
        l.hasOwnProperty(c) && (u = l[c], this[c] = u ? u(n) : n[c]);
      return this.isDefaultPrevented = (n.defaultPrevented != null ? n.defaultPrevented : n.returnValue === !1) ? _f : Co, this.isPropagationStopped = Co, this;
    }
    return P(t.prototype, {
      preventDefault: function() {
        this.defaultPrevented = !0;
        var u = this.nativeEvent;
        u && (u.preventDefault ? u.preventDefault() : typeof u.returnValue != "unknown" && (u.returnValue = !1), this.isDefaultPrevented = _f);
      },
      stopPropagation: function() {
        var u = this.nativeEvent;
        u && (u.stopPropagation ? u.stopPropagation() : typeof u.cancelBubble != "unknown" && (u.cancelBubble = !0), this.isPropagationStopped = _f);
      },
      persist: function() {
      },
      isPersistent: _f
    }), t;
  }
  var Ae = {
    eventPhase: 0,
    bubbles: 0,
    cancelable: 0,
    timeStamp: function(l) {
      return l.timeStamp || Date.now();
    },
    defaultPrevented: 0,
    isTrusted: 0
  }, zf = xt(Ae), bn = P({}, Ae, { view: 0, detail: 0 }), V1 = xt(bn), Wi, $i, _n, Of = P({}, bn, {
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
      return "movementX" in l ? l.movementX : (l !== _n && (_n && l.type === "mousemove" ? (Wi = l.screenX - _n.screenX, $i = l.screenY - _n.screenY) : $i = Wi = 0, _n = l), Wi);
    },
    movementY: function(l) {
      return "movementY" in l ? l.movementY : $i;
    }
  }), Uo = xt(Of), Z1 = P({}, Of, { dataTransfer: 0 }), K1 = xt(Z1), J1 = P({}, bn, { relatedTarget: 0 }), Ii = xt(J1), F1 = P({}, Ae, {
    animationName: 0,
    elapsedTime: 0,
    pseudoElement: 0
  }), w1 = xt(F1), W1 = P({}, Ae, {
    clipboardData: function(l) {
      return "clipboardData" in l ? l.clipboardData : window.clipboardData;
    }
  }), $1 = xt(W1), I1 = P({}, Ae, { data: 0 }), Ho = xt(I1), k1 = {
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
  }, P1 = {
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
  }, lm = {
    Alt: "altKey",
    Control: "ctrlKey",
    Meta: "metaKey",
    Shift: "shiftKey"
  };
  function tm(l) {
    var t = this.nativeEvent;
    return t.getModifierState ? t.getModifierState(l) : (l = lm[l]) ? !!t[l] : !1;
  }
  function ki() {
    return tm;
  }
  var um = P({}, bn, {
    key: function(l) {
      if (l.key) {
        var t = k1[l.key] || l.key;
        if (t !== "Unidentified") return t;
      }
      return l.type === "keypress" ? (l = bf(l), l === 13 ? "Enter" : String.fromCharCode(l)) : l.type === "keydown" || l.type === "keyup" ? P1[l.keyCode] || "Unidentified" : "";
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
  }), em = xt(um), am = P({}, Of, {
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
  }), Bo = xt(am), nm = P({}, Ae, { submitter: 0 }), fm = xt(nm), im = P({}, bn, {
    touches: 0,
    targetTouches: 0,
    changedTouches: 0,
    altKey: 0,
    metaKey: 0,
    ctrlKey: 0,
    shiftKey: 0,
    getModifierState: ki
  }), cm = xt(im), om = P({}, Ae, {
    propertyName: 0,
    elapsedTime: 0,
    pseudoElement: 0
  }), sm = xt(om), rm = P({}, Of, {
    deltaX: function(l) {
      return "deltaX" in l ? l.deltaX : "wheelDeltaX" in l ? -l.wheelDeltaX : 0;
    },
    deltaY: function(l) {
      return "deltaY" in l ? l.deltaY : "wheelDeltaY" in l ? -l.wheelDeltaY : "wheelDelta" in l ? -l.wheelDelta : 0;
    },
    deltaZ: 0,
    deltaMode: 0
  }), vm = xt(rm), mm = P({}, Ae, {
    newState: 0,
    oldState: 0,
    source: 0
  }), dm = xt(mm), ym = [9, 13, 27, 32], Pi = le && "CompositionEvent" in window, zn = null;
  le && "documentMode" in document && (zn = document.documentMode);
  var gm = le && "TextEvent" in window && !zn, po = le && (!Pi || zn && 8 < zn && 11 >= zn), Yo = " ", xo = !1;
  function qo(l, t) {
    switch (l) {
      case "keyup":
        return ym.indexOf(t.keyCode) !== -1;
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
  function Xo(l) {
    return l = l.detail, typeof l == "object" && "data" in l ? l.data : null;
  }
  var Ua = !1;
  function hm(l, t) {
    switch (l) {
      case "compositionend":
        return Xo(t);
      case "keypress":
        return t.which !== 32 ? null : (xo = !0, Yo);
      case "textInput":
        return l = t.data, l === Yo && xo ? null : l;
      default:
        return null;
    }
  }
  function Sm(l, t) {
    if (Ua)
      return l === "compositionend" || !Pi && qo(l, t) ? (l = No(), Af = wi = Te = null, Ua = !1, l) : null;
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
        return po && t.locale !== "ko" ? null : t.data;
      default:
        return null;
    }
  }
  var Em = {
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
  function Go(l) {
    var t = l && l.nodeName && l.nodeName.toLowerCase();
    return t === "input" ? !!Em[l.type] : t === "textarea";
  }
  function jo(l, t, u, e) {
    Na ? Ca ? Ca.push(e) : Ca = [e] : Na = e, t = Mi(t, "onChange"), 0 < t.length && (u = new zf(
      "onChange",
      "change",
      null,
      u,
      e
    ), l.push({ event: u, listeners: t }));
  }
  var On = null, Mn = null;
  function Tm(l) {
    Dv(l, 0);
  }
  function Mf(l) {
    var t = Ie(l);
    if (Ao(t)) return l;
  }
  function Lo(l, t) {
    if (l === "change") return t;
  }
  var Qo = !1;
  if (le) {
    var lc;
    if (le) {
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
    On && (On.detachEvent("onpropertychange", Ko), Mn = On = null);
  }
  function Ko(l) {
    if (l.propertyName === "value" && Mf(Mn)) {
      var t = [];
      jo(
        t,
        Mn,
        l,
        Ki(l)
      ), Ro(Tm, t);
    }
  }
  function Am(l, t, u) {
    l === "focusin" ? (Zo(), On = t, Mn = u, On.attachEvent("onpropertychange", Ko)) : l === "focusout" && Zo();
  }
  function bm(l) {
    if (l === "selectionchange" || l === "keyup" || l === "keydown")
      return Mf(Mn);
  }
  function _m(l, t) {
    if (l === "click") return Mf(t);
  }
  function zm(l, t) {
    if (l === "input" || l === "change")
      return Mf(t);
  }
  function Om(l, t) {
    return l === t && (l !== 0 || 1 / l === 1 / t) || l !== l && t !== t;
  }
  var Pt = typeof Object.is == "function" ? Object.is : Om;
  function Dn(l, t) {
    if (Pt(l, t)) return !0;
    if (typeof l != "object" || l === null || typeof t != "object" || t === null)
      return !1;
    var u = Object.keys(l), e = Object.keys(t);
    if (u.length !== e.length) return !1;
    for (e = 0; e < u.length; e++) {
      var a = u[e];
      if (!Cu.call(t, a) || !Pt(l[a], t[a]))
        return !1;
    }
    return !0;
  }
  function uc(l) {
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
    var u = Jo(l);
    l = 0;
    for (var e; u; ) {
      if (u.nodeType === 3) {
        if (e = l + u.textContent.length, l <= t && e >= t)
          return { node: u, offset: t - l };
        l = e;
      }
      l: {
        for (; u; ) {
          if (u.nextSibling) {
            u = u.nextSibling;
            break l;
          }
          u = u.parentNode;
        }
        u = void 0;
      }
      u = Jo(u);
    }
  }
  function wo(l, t) {
    return l && t ? l === t ? !0 : l && l.nodeType === 3 ? !1 : t && t.nodeType === 3 ? wo(l, t.parentNode) : "contains" in l ? l.contains(t) : l.compareDocumentPosition ? !!(l.compareDocumentPosition(t) & 16) : !1 : !1;
  }
  function Wo(l) {
    l = l != null && l.ownerDocument != null && l.ownerDocument.defaultView != null ? l.ownerDocument.defaultView : window;
    for (var t = uc(l.document); t instanceof l.HTMLIFrameElement; ) {
      try {
        var u = typeof t.contentWindow.location.href == "string";
      } catch {
        u = !1;
      }
      if (u) l = t.contentWindow;
      else break;
      t = uc(l.document);
    }
    return t;
  }
  function ec(l) {
    var t = l && l.nodeName && l.nodeName.toLowerCase();
    return t && (t === "input" && (l.type === "text" || l.type === "search" || l.type === "tel" || l.type === "url" || l.type === "password") || t === "textarea" || l.contentEditable === "true");
  }
  var Mm = le && "documentMode" in document && 11 >= document.documentMode, Ha = null, ac = null, Rn = null, nc = !1;
  function $o(l, t, u) {
    var e = u.window === u ? u.document : u.nodeType === 9 ? u : u.ownerDocument;
    nc || Ha == null || Ha !== uc(e) || (e = Ha, "selectionStart" in e && ec(e) ? e = { start: e.selectionStart, end: e.selectionEnd } : (e = (e.ownerDocument && e.ownerDocument.defaultView || window).getSelection(), e = {
      anchorNode: e.anchorNode,
      anchorOffset: e.anchorOffset,
      focusNode: e.focusNode,
      focusOffset: e.focusOffset
    }), Rn && Dn(Rn, e) || (Rn = e, e = Mi(ac, "onSelect"), 0 < e.length && (t = new zf(
      "onSelect",
      "select",
      null,
      t,
      u
    ), l.push({ event: t, listeners: e }), t.target = Ha)));
  }
  function la(l, t) {
    var u = {};
    return u[l.toLowerCase()] = t.toLowerCase(), u["Webkit" + l] = "webkit" + t, u["Moz" + l] = "moz" + t, u;
  }
  var Ba = {
    animationend: la("Animation", "AnimationEnd"),
    animationiteration: la("Animation", "AnimationIteration"),
    animationstart: la("Animation", "AnimationStart"),
    transitionrun: la("Transition", "TransitionRun"),
    transitionstart: la("Transition", "TransitionStart"),
    transitioncancel: la("Transition", "TransitionCancel"),
    transitionend: la("Transition", "TransitionEnd")
  }, fc = {}, Io = {};
  le && (Io = document.createElement("div").style, "AnimationEvent" in window || (delete Ba.animationend.animation, delete Ba.animationiteration.animation, delete Ba.animationstart.animation), "TransitionEvent" in window || delete Ba.transitionend.transition);
  function ta(l) {
    if (fc[l]) return fc[l];
    if (!Ba[l]) return l;
    var t = Ba[l], u;
    for (u in t)
      if (t.hasOwnProperty(u) && u in Io)
        return fc[l] = t[u];
    return l;
  }
  var ko = ta("animationend"), Po = ta("animationiteration"), ls = ta("animationstart"), Dm = ta("transitionrun"), Rm = ta("transitionstart"), Nm = ta("transitioncancel"), ts = ta("transitionend"), us = /* @__PURE__ */ new Map(), ic = "abort auxClick beforeToggle cancel canPlay canPlayThrough click close contextMenu copy cut drag dragEnd dragEnter dragExit dragLeave dragOver dragStart drop durationChange emptied encrypted ended error fullscreenChange fullscreenError gotPointerCapture input invalid keyDown keyPress keyUp load loadedData loadedMetadata loadStart lostPointerCapture mouseDown mouseMove mouseOut mouseOver mouseUp paste pause play playing pointerCancel pointerDown pointerMove pointerOut pointerOver pointerUp progress rateChange reset resize seeked seeking stalled submit suspend timeUpdate touchCancel touchEnd touchStart volumeChange scroll toggle touchMove waiting wheel".split(
    " "
  );
  ic.push("scrollEnd");
  function _u(l, t) {
    us.set(l, t), cu(t, [l]);
  }
  var Cm = 0;
  function te(l, t) {
    if (l.name != null && l.name !== "auto") return l.name;
    if (t.autoName !== null) return t.autoName;
    l = Du.identifierPrefix;
    var u = Cm++;
    return l = "_" + l + "t_" + u.toString(32) + "_", t.autoName = l;
  }
  function es(l) {
    if (l == null || typeof l == "string")
      return l;
    var t = null, u = Pa;
    if (u !== null)
      for (var e = 0; e < u.length; e++) {
        var a = l[u[e]];
        if (a != null) {
          if (a === "none") return "none";
          t = t == null ? a : t + (" " + a);
        }
      }
    return t ?? l.default;
  }
  function ue(l, t) {
    return l = es(l), t = es(t), t == null ? l === "auto" ? null : l : t === "auto" ? null : t;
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
  }, su = [], pa = 0, cc = 0;
  function Rf() {
    for (var l = pa, t = cc = pa = 0; t < l; ) {
      var u = su[t];
      su[t++] = null;
      var e = su[t];
      su[t++] = null;
      var a = su[t];
      su[t++] = null;
      var n = su[t];
      if (su[t++] = null, e !== null && a !== null) {
        var f = e.pending;
        f === null ? a.next = a : (a.next = f.next, f.next = a), e.pending = a;
      }
      n !== 0 && as(u, a, n);
    }
  }
  function Nf(l, t, u, e) {
    su[pa++] = l, su[pa++] = t, su[pa++] = u, su[pa++] = e, cc |= e, l.lanes |= e, l = l.alternate, l !== null && (l.lanes |= e);
  }
  function oc(l, t, u, e) {
    return Nf(l, t, u, e), Cf(l);
  }
  function ua(l, t) {
    return Nf(l, null, null, t), Cf(l);
  }
  function as(l, t, u) {
    l.lanes |= u;
    var e = l.alternate;
    e !== null && (e.lanes |= u);
    for (var a = !1, n = l.return; n !== null; )
      n.childLanes |= u, e = n.alternate, e !== null && (e.childLanes |= u), n.tag === 22 && (l = n.stateNode, l === null || l._visibility & 1 || (a = !0)), l = n, n = n.return;
    return l.tag === 3 ? (n = l.stateNode, a && t !== null && (a = 31 - I(u), l = n.hiddenUpdates, e = l[a], e === null ? l[a] = [t] : e.push(t), t.lane = u | 536870912), n) : null;
  }
  function Cf(l) {
    if (50 < $n)
      throw $n = 0, Ei = null, Error(o(185));
    for (var t = l.return; t !== null; )
      l = t, t = l.return;
    return l.tag === 3 ? l.stateNode : null;
  }
  var Ya = {};
  function Um(l, t, u, e) {
    this.tag = l, this.key = u, this.sibling = this.child = this.return = this.stateNode = this.type = this.elementType = null, this.index = 0, this.refCleanup = this.ref = null, this.pendingProps = t, this.dependencies = this.memoizedState = this.updateQueue = this.memoizedProps = null, this.mode = e, this.subtreeFlags = this.flags = 0, this.deletions = null, this.childLanes = this.lanes = 0, this.alternate = null;
  }
  function Zt(l, t, u, e) {
    return new Um(l, t, u, e);
  }
  function sc(l) {
    return l = l.prototype, !(!l || !l.isReactComponent);
  }
  function ee(l, t) {
    var u = l.alternate;
    return u === null ? (u = Zt(
      l.tag,
      t,
      l.key,
      l.mode
    ), u.elementType = l.elementType, u.type = l.type, u.stateNode = l.stateNode, u.alternate = l, l.alternate = u) : (u.pendingProps = t, u.type = l.type, u.flags = 0, u.subtreeFlags = 0, u.deletions = null), u.flags = l.flags & 1206910976, u.childLanes = l.childLanes, u.lanes = l.lanes, u.child = l.child, u.memoizedProps = l.memoizedProps, u.memoizedState = l.memoizedState, u.updateQueue = l.updateQueue, t = l.dependencies, u.dependencies = t === null ? null : { lanes: t.lanes, firstContext: t.firstContext }, u.sibling = l.sibling, u.index = l.index, u.ref = l.ref, u.refCleanup = l.refCleanup, u;
  }
  function ns(l, t) {
    l.flags &= 1206910978;
    var u = l.alternate;
    return u === null ? (l.childLanes = 0, l.lanes = t, l.child = null, l.subtreeFlags = 0, l.memoizedProps = null, l.memoizedState = null, l.updateQueue = null, l.dependencies = null, l.stateNode = null) : (l.childLanes = u.childLanes, l.lanes = u.lanes, l.child = u.child, l.subtreeFlags = 0, l.deletions = null, l.memoizedProps = u.memoizedProps, l.memoizedState = u.memoizedState, l.updateQueue = u.updateQueue, l.type = u.type, t = u.dependencies, l.dependencies = t === null ? null : {
      lanes: t.lanes,
      firstContext: t.firstContext
    }), l;
  }
  function Uf(l, t, u, e, a, n) {
    var f = 0;
    if (e = l, typeof e == "function") sc(e) && (f = 1);
    else if (typeof e == "string")
      f = ny(
        l,
        u,
        Bl.current
      ) ? 26 : l === "html" || l === "head" || l === "body" ? 27 : 5;
    else
      l: switch (e) {
        case Lt:
          return l = Zt(31, u, t, a), l.elementType = Lt, l.lanes = n, l;
        case dt:
          return ea(u.children, a, n, t);
        case lt:
          f = 8, a |= 24;
          break;
        case pt:
          return l = Zt(12, u, t, a | 2), l.elementType = pt, l.lanes = n, l;
        case Z:
          return l = Zt(13, u, t, a), l.elementType = Z, l.lanes = n, l;
        case K:
          return l = Zt(19, u, t, a), l.elementType = K, l.lanes = n, l;
        case fu:
        case y:
          return l = a | 32, l = Zt(30, u, t, l), l.elementType = y, l.lanes = n, l.stateNode = {
            autoName: null,
            paired: null,
            clones: null,
            ref: null
          }, l;
        default:
          if (typeof e == "object" && e !== null)
            switch (e.$$typeof) {
              case Kl:
                f = 10;
                break l;
              case Su:
                f = 9;
                break l;
              case N:
                f = 11;
                break l;
              case yl:
                f = 14;
                break l;
              case Sl:
                f = 16, e = null;
                break l;
            }
          f = 29, u = Error(
            o(130, l === null ? "null" : typeof l, "")
          ), e = null;
      }
    return t = Zt(f, u, t, a), t.elementType = l, t.type = e, t.lanes = n, t;
  }
  function ea(l, t, u, e) {
    return l = Zt(7, l, e, t), l.lanes = u, l;
  }
  function rc(l, t, u) {
    return l = Zt(6, l, null, t), l.lanes = u, l;
  }
  function fs(l) {
    var t = Zt(18, null, null, 0);
    return t.stateNode = l, t;
  }
  function vc(l, t, u) {
    return t = Zt(
      4,
      l.children !== null ? l.children : [],
      l.key,
      t
    ), t.lanes = u, t.stateNode = {
      containerInfo: l.containerInfo,
      pendingChildren: null,
      implementation: l.implementation
    }, t;
  }
  var is = /* @__PURE__ */ new WeakMap();
  function ru(l, t) {
    if (typeof l == "object" && l !== null) {
      var u = is.get(l);
      return u !== void 0 ? u : (t = {
        value: l,
        source: t,
        stack: $u(t)
      }, is.set(l, t), t);
    }
    return {
      value: l,
      source: t,
      stack: $u(t)
    };
  }
  var xa = [], qa = 0, Hf = null, Nn = 0, vu = [], mu = 0, be = null, xu = 1, qu = "";
  function ae(l, t) {
    xa[qa++] = Nn, xa[qa++] = Hf, Hf = l, Nn = t;
  }
  function cs(l, t, u) {
    vu[mu++] = xu, vu[mu++] = qu, vu[mu++] = be, be = l;
    var e = xu;
    l = qu;
    var a = 32 - I(e) - 1;
    e &= ~(1 << a), u += 1;
    var n = 32 - I(t) + a;
    if (30 < n) {
      var f = a - a % 5;
      n = (e & (1 << f) - 1).toString(32), e >>= f, a -= f, xu = 1 << 32 - I(t) + a | u << a | e, qu = n + l;
    } else
      xu = 1 << n | u << a | e, qu = l;
  }
  function Bf(l) {
    l.return !== null && (ae(l, 1), cs(l, 1, 0));
  }
  function mc(l) {
    for (; l === Hf; )
      Hf = xa[--qa], xa[qa] = null, Nn = xa[--qa], xa[qa] = null;
    for (; l === be; )
      be = vu[--mu], vu[mu] = null, qu = vu[--mu], vu[mu] = null, xu = vu[--mu], vu[mu] = null;
  }
  function os(l, t) {
    vu[mu++] = xu, vu[mu++] = qu, vu[mu++] = be, xu = t.id, qu = t.overflow, be = l;
  }
  var St = null, pl = null, al = !1, _e = null, du = !1, dc = Error(o(519));
  function ze(l) {
    var t = Error(
      o(
        418,
        1 < arguments.length && arguments[1] !== void 0 && arguments[1] ? "text" : "HTML",
        ""
      )
    );
    throw Cn(ru(t, l)), dc;
  }
  function ss(l) {
    var t = l.stateNode, u = l.type, e = l.memoizedProps;
    switch (t[dl] = l, t[El] = e, u) {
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
        for (u = 0; u < kn.length; u++)
          il(kn[u], t);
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
          e.value,
          e.defaultValue,
          e.checked,
          e.defaultChecked,
          e.type,
          e.name,
          !0
        );
        break;
      case "select":
        il("invalid", t);
        break;
      case "textarea":
        il("invalid", t), zo(t, e.value, e.defaultValue, e.children);
    }
    u = e.children, typeof u != "string" && typeof u != "number" && typeof u != "bigint" || t.textContent === "" + u || e.suppressHydrationWarning === !0 || Uv(t.textContent, u) ? (e.popover != null && (il("beforetoggle", t), il("toggle", t)), e.onScroll != null && il("scroll", t), e.onScrollEnd != null && il("scrollend", t), e.onClick != null && (t.onclick = Yu), t = !0) : t = !1, t || ze(l, !0);
  }
  function pf(l) {
    for (St = l.return; St; )
      switch (St.tag) {
        case 5:
        case 31:
        case 13:
          du = !1;
          return;
        case 27:
        case 3:
          du = !0;
          return;
        default:
          St = St.return;
      }
  }
  function Xa(l) {
    if (l !== St) return !1;
    if (!al) return pf(l), al = !0, !1;
    var t = l.tag, u;
    if ((u = t !== 3 && t !== 27) && ((u = t === 5) && (u = l.type, u = !(u !== "form" && u !== "button") || Z0(l.type, l.memoizedProps)), u = !u), u && pl && ze(l), pf(l), t === 13) {
      if (l = l.memoizedState, l = l !== null ? l.dehydrated : null, !l) throw Error(o(317));
      pl = $v(l);
    } else if (t === 31) {
      if (l = l.memoizedState, l = l !== null ? l.dehydrated : null, !l) throw Error(o(317));
      pl = $v(l);
    } else
      t === 27 ? (t = pl, je(l.type) ? (l = P0, P0 = null, pl = l) : pl = t) : pl = St ? gu(l.stateNode.nextSibling) : null;
    return !0;
  }
  function aa() {
    pl = St = null, al = !1;
  }
  function yc() {
    var l = _e;
    return l !== null && (Ft === null ? Ft = l : Ft.push.apply(
      Ft,
      l
    ), _e = null), l;
  }
  function Cn(l) {
    _e === null ? _e = [l] : _e.push(l);
  }
  var gc = Yt(null), na = null, ne = null;
  function Oe(l, t, u) {
    ll(gc, t._currentValue), t._currentValue = u;
  }
  function fe(l) {
    l._currentValue = gc.current, Ol(gc);
  }
  function Yf(l, t, u) {
    for (; l !== null; ) {
      var e = l.alternate;
      if ((l.childLanes & t) !== t ? (l.childLanes |= t, e !== null && (e.childLanes |= t)) : e !== null && (e.childLanes & t) !== t && (e.childLanes |= t), l === u) break;
      l = l.return;
    }
  }
  function hc(l, t, u, e) {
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
              n.lanes |= u, c = n.alternate, c !== null && (c.lanes |= u), Yf(
                n.return,
                u,
                l
              ), e || (f = null);
              break l;
            }
          n = c.next;
        }
      } else if (a.tag === 18) {
        if (f = a.return, f === null) throw Error(o(341));
        f.lanes |= u, n = f.alternate, n !== null && (n.lanes |= u), Yf(f, u, l), f = null;
      } else
        a.tag === 13 && a.memoizedState !== null && a.memoizedState.dehydrated === null ? (a.lanes |= u, f = a.alternate, f !== null && (f.lanes |= u), Yf(
          a.return,
          u,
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
  function fa(l, t, u, e) {
    l = null;
    for (var a = t, n = !1; a !== null; ) {
      if (!n) {
        if ((a.flags & 524288) !== 0) n = !0;
        else if ((a.flags & 262144) !== 0) break;
      }
      if (a.tag === 10) {
        var f = a.alternate;
        if (f === null) throw Error(o(387));
        if (f = f.memoizedProps, f !== null) {
          var c = a.type;
          Pt(a.pendingProps.value, f.value) || (l !== null ? l.push(c) : l = [c]);
        }
      } else if (a === me.current) {
        if (f = a.alternate, f === null) throw Error(o(387));
        f.memoizedState.memoizedState !== a.memoizedState.memoizedState && (l !== null ? l.push(sn) : l = [sn]);
      }
      a = a.return;
    }
    return l !== null && hc(
      t,
      l,
      u,
      e
    ), t.flags |= 262144, l !== null;
  }
  function xf(l) {
    for (l = l.firstContext; l !== null; ) {
      if (!Pt(
        l.context._currentValue,
        l.memoizedValue
      ))
        return !0;
      l = l.next;
    }
    return !1;
  }
  function ia(l) {
    na = l, ne = null, l = l.dependencies, l !== null && (l.firstContext = null);
  }
  function _t(l) {
    return rs(na, l);
  }
  function qf(l, t) {
    return na === null && ia(l), rs(l, t);
  }
  function rs(l, t) {
    var u = t._currentValue;
    if (t = { context: t, memoizedValue: u, next: null }, ne === null) {
      if (l === null) throw Error(o(308));
      ne = t, l.dependencies = { lanes: 0, firstContext: t }, l.flags |= 524288;
    } else ne = ne.next = t;
    return u;
  }
  var Hm = typeof AbortController < "u" ? AbortController : function() {
    var l = [], t = this.signal = {
      aborted: !1,
      addEventListener: function(u, e) {
        l.push(e);
      }
    };
    this.abort = function() {
      t.aborted = !0, l.forEach(function(u) {
        return u();
      });
    };
  }, Bm = i.unstable_scheduleCallback, pm = i.unstable_NormalPriority, ot = {
    $$typeof: Kl,
    Consumer: null,
    Provider: null,
    _currentValue: null,
    _currentValue2: null,
    _threadCount: 0
  };
  function Sc() {
    return {
      controller: new Hm(),
      data: /* @__PURE__ */ new Map(),
      refCount: 0
    };
  }
  function Un(l) {
    l.refCount--, l.refCount === 0 && Bm(pm, function() {
      l.controller.abort();
    });
  }
  function vs(l, t) {
    if ((l.pendingLanes & 4194048) !== 0) {
      var u = l.transitionTypes;
      for (u === null && (u = l.transitionTypes = []), l = 0; l < t.length; l++) {
        var e = t[l];
        u.indexOf(e) === -1 && u.push(e);
      }
    }
  }
  var Hn = null;
  function Ym(l) {
    var t = l.transitionTypes;
    return l.transitionTypes = null, t;
  }
  var Bn = null, Ec = 0, ca = 0, Ga = null;
  function xm(l, t) {
    if (Bn === null) {
      var u = Bn = [];
      Ec = 0, ca = Y0(), Ga = {
        status: "pending",
        value: void 0,
        then: function(e) {
          u.push(e);
        }
      };
    }
    return Ec++, t.then(ms, ms), t;
  }
  function ms() {
    if (--Ec === 0 && (Hn = null, Bn !== null)) {
      Ga !== null && (Ga.status = "fulfilled");
      var l = Bn;
      Bn = null, ca = 0, Ga = null;
      for (var t = 0; t < l.length; t++) (0, l[t])();
    }
  }
  function qm(l, t) {
    var u = [], e = {
      status: "pending",
      value: null,
      reason: null,
      then: function(a) {
        u.push(a);
      }
    };
    return l.then(
      function() {
        e.status = "fulfilled", e.value = t;
        for (var a = 0; a < u.length; a++) (0, u[a])(t);
      },
      function(a) {
        for (e.status = "rejected", e.reason = a, a = 0; a < u.length; a++)
          (0, u[a])(void 0);
      }
    ), e;
  }
  var ds = B.S;
  B.S = function(l, t) {
    if (fv = Ct(), typeof t == "object" && t !== null && typeof t.then == "function" && xm(l, t), Hn !== null)
      for (var u = en; u !== null; )
        vs(u, Hn), u = u.next;
    if (u = l.types, u !== null) {
      for (var e = en; e !== null; )
        vs(e, u), e = e.next;
      if (ca !== 0) {
        e = Hn, e === null && (e = Hn = []);
        for (var a = 0; a < u.length; a++) {
          var n = u[a];
          e.indexOf(n) === -1 && e.push(n);
        }
      }
    }
    ds !== null && ds(l, t);
  };
  var oa = Yt(null);
  function Tc() {
    var l = oa.current;
    return l !== null ? l : Ul.pooledCache;
  }
  function Xf(l, t) {
    t === null ? ll(oa, oa.current) : ll(oa, t.pool);
  }
  function ys() {
    var l = Tc();
    return l === null ? null : { parent: ot._currentValue, pool: l };
  }
  var ja = Error(o(460)), Ac = Error(o(474)), Gf = Error(o(542)), jf = { then: function() {
  } };
  function gs(l) {
    return l = l.status, l === "fulfilled" || l === "rejected";
  }
  function hs(l, t, u) {
    switch (u = l[u], u === void 0 ? l.push(t) : u !== t && (t.then(Yu, Yu), t = u), t.status) {
      case "fulfilled":
        return t.value;
      case "rejected":
        throw l = t.reason, Es(l), l === void 0 && !("reason" in t) ? Error(o(600)) : l;
      default:
        if (typeof t.status == "string") t.then(Yu, Yu);
        else {
          if (l = Ul, l !== null && 100 < l.shellSuspendCounter)
            throw Error(o(482));
          l = t, l.status = "pending", l.then(
            function(e) {
              if (t.status === "pending") {
                var a = t;
                a.status = "fulfilled", a.value = e;
              }
            },
            function(e) {
              if (t.status === "pending") {
                var a = t;
                a.status = "rejected", a.reason = e;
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
        throw ra = t, ja;
    }
  }
  function sa(l) {
    try {
      var t = l._init;
      return t(l._payload);
    } catch (u) {
      throw u !== null && typeof u == "object" && typeof u.then == "function" ? (ra = u, ja) : u;
    }
  }
  var ra = null;
  function Ss() {
    if (ra === null) throw Error(o(459));
    var l = ra;
    return ra = null, l;
  }
  function Es(l) {
    if (l === ja || l === Gf)
      throw Error(o(483));
  }
  var La = null, pn = 0;
  function Lf(l) {
    var t = pn;
    return pn += 1, La === null && (La = []), hs(La, l, t);
  }
  function Me(l, t) {
    t = t.props.ref, l.ref = t !== void 0 ? t : null;
  }
  function Qf(l, t) {
    throw t.$$typeof === Q ? Error(o(525)) : (l = Object.prototype.toString.call(t), Error(
      o(
        31,
        l === "[object Object]" ? "object with keys {" + Object.keys(t).join(", ") + "}" : l
      )
    ));
  }
  function Ts(l) {
    function t(h, d) {
      if (l) {
        var E = h.deletions;
        E === null ? (h.deletions = [d], h.flags |= 16) : E.push(d);
      }
    }
    function u(h, d) {
      if (!l) return null;
      for (; d !== null; )
        t(h, d), d = d.sibling;
      return null;
    }
    function e(h) {
      for (var d = /* @__PURE__ */ new Map(); h !== null; )
        h.key === null ? d.set(h.index, h) : d.set(h.key, h), h = h.sibling;
      return d;
    }
    function a(h, d) {
      return h = ee(h, d), h.index = 0, h.sibling = null, h;
    }
    function n(h, d, E) {
      return h.index = E, l ? (E = h.alternate, E !== null ? (E = E.index, E < d ? (h.flags |= 2, d) : E) : (h.flags |= 134217730, d)) : (h.flags |= 1048576, d);
    }
    function f(h) {
      return l && h.alternate === null && (h.flags |= 134217730), h;
    }
    function c(h, d, E, _) {
      return d === null || d.tag !== 6 ? (d = rc(E, h.mode, _), d.return = h, d) : (d = a(d, E), d.return = h, d);
    }
    function v(h, d, E, _) {
      var p = E.type;
      return p === dt ? (h = A(
        h,
        d,
        E.props.children,
        _,
        E.key
      ), Me(h, E), h) : d !== null && (d.elementType === p || typeof p == "object" && p !== null && p.$$typeof === Sl && sa(p) === d.type) ? (d = a(d, E.props), Me(d, E), d.return = h, d) : (d = Uf(
        E.type,
        E.key,
        E.props,
        null,
        h.mode,
        _
      ), Me(d, E), d.return = h, d);
    }
    function S(h, d, E, _) {
      return d === null || d.tag !== 4 || d.stateNode.containerInfo !== E.containerInfo || d.stateNode.implementation !== E.implementation ? (d = vc(E, h.mode, _), d.return = h, d) : (d = a(d, E.children || []), d.return = h, d);
    }
    function A(h, d, E, _, p) {
      return d === null || d.tag !== 7 ? (d = ea(
        E,
        h.mode,
        _,
        p
      ), d.return = h, d) : (d = a(d, E), d.return = h, d);
    }
    function z(h, d, E) {
      if (typeof d == "string" && d !== "" || typeof d == "number" || typeof d == "bigint")
        return d = rc(
          "" + d,
          h.mode,
          E
        ), d.return = h, d;
      if (typeof d == "object" && d !== null) {
        switch (d.$$typeof) {
          case Pl:
            return E = Uf(
              d.type,
              d.key,
              d.props,
              null,
              h.mode,
              E
            ), Me(E, d), E.return = h, E;
          case Zl:
            return d = vc(
              d,
              h.mode,
              E
            ), d.return = h, d;
          case Sl:
            return d = sa(d), z(h, d, E);
        }
        if (gl(d) || X(d))
          return d = ea(
            d,
            h.mode,
            E,
            null
          ), d.return = h, d;
        if (typeof d.then == "function")
          return z(h, Lf(d), E);
        if (d.$$typeof === Kl)
          return z(
            h,
            qf(h, d),
            E
          );
        Qf(h, d);
      }
      return null;
    }
    function g(h, d, E, _) {
      var p = d !== null ? d.key : null;
      if (typeof E == "string" && E !== "" || typeof E == "number" || typeof E == "bigint")
        return p !== null ? null : c(h, d, "" + E, _);
      if (typeof E == "object" && E !== null) {
        switch (E.$$typeof) {
          case Pl:
            return E.key === p ? v(h, d, E, _) : null;
          case Zl:
            return E.key === p ? S(h, d, E, _) : null;
          case Sl:
            return E = sa(E), g(h, d, E, _);
        }
        if (gl(E) || X(E))
          return p !== null ? null : A(h, d, E, _, null);
        if (typeof E.then == "function")
          return g(
            h,
            d,
            Lf(E),
            _
          );
        if (E.$$typeof === Kl)
          return g(
            h,
            d,
            qf(h, E),
            _
          );
        Qf(h, E);
      }
      return null;
    }
    function T(h, d, E, _, p) {
      if (typeof _ == "string" && _ !== "" || typeof _ == "number" || typeof _ == "bigint")
        return h = h.get(E) || null, c(d, h, "" + _, p);
      if (typeof _ == "object" && _ !== null) {
        switch (_.$$typeof) {
          case Pl:
            return h = h.get(
              _.key === null ? E : _.key
            ) || null, v(d, h, _, p);
          case Zl:
            return h = h.get(
              _.key === null ? E : _.key
            ) || null, S(d, h, _, p);
          case Sl:
            return _ = sa(_), T(
              h,
              d,
              E,
              _,
              p
            );
        }
        if (gl(_) || X(_))
          return h = h.get(E) || null, A(d, h, _, p, null);
        if (typeof _.then == "function")
          return T(
            h,
            d,
            E,
            Lf(_),
            p
          );
        if (_.$$typeof === Kl)
          return T(
            h,
            d,
            E,
            qf(d, _),
            p
          );
        Qf(d, _);
      }
      return null;
    }
    function R(h, d, E, _) {
      for (var p = null, vl = null, j = d, F = d = 0, vt = null; j !== null && F < E.length; F++) {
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
        l && j && hl.alternate === null && t(h, j), d = n(hl, d, F), vl === null ? p = hl : vl.sibling = hl, vl = hl, j = vt;
      }
      if (F === E.length)
        return u(h, j), al && ae(h, F), p;
      if (j === null) {
        for (; F < E.length; F++)
          j = z(h, E[F], _), j !== null && (d = n(
            j,
            d,
            F
          ), vl === null ? p = j : vl.sibling = j, vl = j);
        return al && ae(h, F), p;
      }
      for (j = e(j); F < E.length; F++)
        vt = T(
          j,
          h,
          F,
          E[F],
          _
        ), vt !== null && (l && (hl = vt.alternate, hl !== null && j.delete(hl.key === null ? F : hl.key)), d = n(
          vt,
          d,
          F
        ), vl === null ? p = vt : vl.sibling = vt, vl = vt);
      return l && j.forEach(function(Ke) {
        return t(h, Ke);
      }), al && ae(h, F), p;
    }
    function x(h, d, E, _) {
      if (E == null) throw Error(o(151));
      for (var p = null, vl = null, j = d, F = d = 0, vt = null, hl = E.next(); j !== null && !hl.done; F++, hl = E.next()) {
        j.index > F ? (vt = j, j = null) : vt = j.sibling;
        var Ke = g(h, j, hl.value, _);
        if (Ke === null) {
          j === null && (j = vt);
          break;
        }
        l && j && Ke.alternate === null && t(h, j), d = n(Ke, d, F), vl === null ? p = Ke : vl.sibling = Ke, vl = Ke, j = vt;
      }
      if (hl.done)
        return u(h, j), al && ae(h, F), p;
      if (j === null) {
        for (; !hl.done; F++, hl = E.next())
          hl = z(h, hl.value, _), hl !== null && (d = n(hl, d, F), vl === null ? p = hl : vl.sibling = hl, vl = hl);
        return al && ae(h, F), p;
      }
      for (j = e(j); !hl.done; F++, hl = E.next())
        hl = T(j, h, F, hl.value, _), hl !== null && (l && (vt = hl.alternate, vt !== null && j.delete(
          vt.key === null ? F : vt.key
        )), d = n(hl, d, F), vl === null ? p = hl : vl.sibling = hl, vl = hl);
      return l && j.forEach(function(hy) {
        return t(h, hy);
      }), al && ae(h, F), p;
    }
    function ul(h, d, E, _) {
      if (typeof E == "object" && E !== null && E.type === dt && E.key === null && E.props.ref === void 0 && (E = E.props.children), typeof E == "object" && E !== null) {
        switch (E.$$typeof) {
          case Pl:
            l: {
              for (var p = E.key; d !== null; ) {
                if (d.key === p) {
                  if (p = E.type, p === dt) {
                    if (d.tag === 7) {
                      u(
                        h,
                        d.sibling
                      ), _ = a(
                        d,
                        E.props.children
                      ), Me(_, E), _.return = h, h = _;
                      break l;
                    }
                  } else if (d.elementType === p || typeof p == "object" && p !== null && p.$$typeof === Sl && sa(p) === d.type) {
                    u(
                      h,
                      d.sibling
                    ), _ = a(d, E.props), Me(_, E), _.return = h, h = _;
                    break l;
                  }
                  u(h, d);
                  break;
                } else t(h, d);
                d = d.sibling;
              }
              E.type === dt ? (_ = ea(
                E.props.children,
                h.mode,
                _,
                E.key
              ), Me(_, E), _.return = h, h = _) : (_ = Uf(
                E.type,
                E.key,
                E.props,
                null,
                h.mode,
                _
              ), Me(_, E), _.return = h, h = _);
            }
            return f(h);
          case Zl:
            l: {
              for (p = E.key; d !== null; ) {
                if (d.key === p)
                  if (d.tag === 4 && d.stateNode.containerInfo === E.containerInfo && d.stateNode.implementation === E.implementation) {
                    u(
                      h,
                      d.sibling
                    ), _ = a(d, E.children || []), _.return = h, h = _;
                    break l;
                  } else {
                    u(h, d);
                    break;
                  }
                else t(h, d);
                d = d.sibling;
              }
              _ = vc(E, h.mode, _), _.return = h, h = _;
            }
            return f(h);
          case Sl:
            return E = sa(E), ul(
              h,
              d,
              E,
              _
            );
        }
        if (gl(E))
          return R(
            h,
            d,
            E,
            _
          );
        if (X(E)) {
          if (p = X(E), typeof p != "function") throw Error(o(150));
          return E = p.call(E), x(
            h,
            d,
            E,
            _
          );
        }
        if (typeof E.then == "function")
          return ul(
            h,
            d,
            Lf(E),
            _
          );
        if (E.$$typeof === Kl)
          return ul(
            h,
            d,
            qf(h, E),
            _
          );
        Qf(h, E);
      }
      return typeof E == "string" && E !== "" || typeof E == "number" || typeof E == "bigint" ? (E = "" + E, d !== null && d.tag === 6 ? (u(h, d.sibling), _ = a(d, E), _.return = h, h = _) : (u(h, d), _ = rc(E, h.mode, _), _.return = h, h = _), f(h)) : u(h, d);
    }
    return function(h, d, E, _) {
      try {
        pn = 0;
        var p = ul(
          h,
          d,
          E,
          _
        );
        return La = null, p;
      } catch (j) {
        if (j === ja || j === Gf) throw j;
        var vl = Zt(29, j, null, h.mode);
        return vl.lanes = _, vl.return = h, vl;
      } finally {
      }
    };
  }
  var va = Ts(!0), As = Ts(!1), De = !1;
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
  function Re(l) {
    return { lane: l, tag: 0, payload: null, callback: null, next: null };
  }
  function Ne(l, t, u) {
    var e = l.updateQueue;
    if (e === null) return null;
    if (e = e.shared, (Tl & 2) !== 0) {
      var a = e.pending;
      return a === null ? t.next = t : (t.next = a.next, a.next = t), e.pending = t, t = Cf(l), as(l, null, u), t;
    }
    return Nf(l, e, t, u), Cf(l);
  }
  function Yn(l, t, u) {
    if (t = t.updateQueue, t !== null && (t = t.shared, (u & 4194048) !== 0)) {
      var e = t.lanes;
      e &= l.pendingLanes, u |= e, t.lanes = u, Qt(l, u);
    }
  }
  function zc(l, t) {
    var u = l.updateQueue, e = l.alternate;
    if (e !== null && (e = e.updateQueue, u === e)) {
      var a = null, n = null;
      if (u = u.firstBaseUpdate, u !== null) {
        do {
          var f = {
            lane: u.lane,
            tag: u.tag,
            payload: u.payload,
            callback: null,
            next: null
          };
          n === null ? a = n = f : n = n.next = f, u = u.next;
        } while (u !== null);
        n === null ? a = n = t : n = n.next = t;
      } else a = n = t;
      u = {
        baseState: e.baseState,
        firstBaseUpdate: a,
        lastBaseUpdate: n,
        shared: e.shared,
        callbacks: e.callbacks
      }, l.updateQueue = u;
      return;
    }
    l = u.lastBaseUpdate, l === null ? u.firstBaseUpdate = t : l.next = t, u.lastBaseUpdate = t;
  }
  var Oc = !1;
  function xn() {
    if (Oc) {
      var l = Ga;
      if (l !== null) throw l;
    }
  }
  function qn(l, t, u, e) {
    Oc = !1;
    var a = l.updateQueue;
    De = !1;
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
        if (T ? (rl & g) === g : (e & g) === g) {
          g !== 0 && g === ca && (Oc = !0), A !== null && (A = A.next = {
            lane: 0,
            tag: c.tag,
            payload: c.payload,
            callback: null,
            next: null
          });
          l: {
            var R = l, x = c;
            g = t;
            var ul = u;
            switch (x.tag) {
              case 1:
                if (R = x.payload, typeof R == "function") {
                  z = R.call(ul, z, g);
                  break l;
                }
                z = R;
                break l;
              case 3:
                R.flags = R.flags & -65537 | 128;
              case 0:
                if (R = x.payload, g = typeof R == "function" ? R.call(ul, z, g) : R, g == null) break l;
                z = P({}, z, g);
                break l;
              case 2:
                De = !0;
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
      A === null && (v = z), a.baseState = v, a.firstBaseUpdate = S, a.lastBaseUpdate = A, n === null && (a.shared.lanes = 0), xe |= f, l.lanes = f, l.memoizedState = z;
    }
  }
  function bs(l, t) {
    if (typeof l != "function")
      throw Error(o(191, l));
    l.call(t);
  }
  function _s(l, t) {
    var u = l.callbacks;
    if (u !== null)
      for (l.callbacks = null, l = 0; l < u.length; l++)
        bs(u[l], t);
  }
  var Ce = Yt(null), Vf = Yt(0);
  function zs(l, t) {
    l = re, ll(Vf, l), ll(Ce, t), re = l | t.baseLanes;
  }
  function Mc() {
    ll(Vf, re), ll(Ce, Ce.current);
  }
  function Dc() {
    re = Vf.current, Ol(Ce), Ol(Vf);
  }
  var zt = Yt(null), Ht = null;
  function Ue(l) {
    var t = l.alternate;
    ll(Ot, Ot.current & 1), ll(zt, l), Ht === null && (t === null || Ce.current !== null || t.memoizedState !== null) && (Ht = l);
  }
  function Rc(l) {
    ll(Ot, Ot.current), ll(zt, l), Ht === null && (Ht = l);
  }
  function Os(l) {
    l.tag === 22 ? (ll(Ot, Ot.current), ll(zt, l), Ht === null && (Ht = l)) : He();
  }
  function He() {
    ll(Ot, Ot.current), ll(zt, zt.current);
  }
  function lu(l) {
    Ol(zt), Ht === l && (Ht = null), Ol(Ot);
  }
  var Ot = Yt(0);
  function Xn(l, t) {
    ll(zt, zt.current), ll(Ot, t);
  }
  function Nc(l) {
    Ol(Ot), Ol(zt), Ht === l && (Ht = null);
  }
  function Zf(l) {
    for (var t = l; t !== null; ) {
      if (t.tag === 13) {
        var u = t.memoizedState;
        if (u !== null && (u = u.dehydrated, u === null || I0(u) || k0(u)))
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
  var ie = 0, tl = null, Dl = null, st = null, Kf = !1, Qa = !1, ma = !1, Jf = 0, Gn = 0, Va = null, Xm = 0;
  function $l() {
    throw Error(o(321));
  }
  function Cc(l, t) {
    if (t === null) return !1;
    for (var u = 0; u < t.length && u < l.length; u++)
      if (!Pt(l[u], t[u])) return !1;
    return !0;
  }
  function Uc(l, t, u, e, a, n) {
    return ie = n, tl = t, t.memoizedState = null, t.updateQueue = null, t.lanes = 0, B.H = l === null || l.memoizedState === null ? cr : or, ma = !1, n = u(e, a), ma = !1, Qa && (n = Ds(
      t,
      u,
      e,
      a
    )), Ms(l), n;
  }
  function Ms(l) {
    B.H = Pf;
    var t = Dl !== null && Dl.next !== null;
    if (ie = 0, st = Dl = tl = null, Kf = !1, Gn = 0, Va = null, t) throw Error(o(300));
    l === null || rt || (l = l.dependencies, l !== null && xf(l) && (rt = !0));
  }
  function Ds(l, t, u, e) {
    tl = l;
    var a = 0;
    do {
      if (Qa && (Va = null), Gn = 0, Qa = !1, 25 <= a) throw Error(o(301));
      if (a += 1, st = Dl = null, l.updateQueue != null) {
        var n = l.updateQueue;
        n.lastEffect = null, n.events = null, n.stores = null, n.memoCache != null && (n.memoCache.index = 0);
      }
      B.H = Jm, n = t(u, e);
    } while (Qa);
    return n;
  }
  function Gm() {
    var l = B.H, t = l.useState()[0];
    return t = typeof t.then == "function" ? jn(t) : t, l = l.useState()[0], (Dl !== null ? Dl.memoizedState : null) !== l && (tl.flags |= 1024), t;
  }
  function Hc() {
    var l = Jf !== 0;
    return Jf = 0, l;
  }
  function Bc(l, t, u) {
    t.updateQueue = l.updateQueue, t.flags &= -2053, l.lanes &= ~u;
  }
  function pc(l) {
    if (Kf) {
      for (l = l.memoizedState; l !== null; ) {
        var t = l.queue;
        t !== null && (t.pending = null), l = l.next;
      }
      Kf = !1;
    }
    ie = 0, st = Dl = tl = null, Qa = !1, Gn = Jf = 0, Va = null;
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
  function et() {
    if (Dl === null) {
      var l = tl.alternate;
      l = l !== null ? l.memoizedState : null;
    } else l = Dl.next;
    var t = st === null ? tl.memoizedState : st.next;
    if (t !== null)
      st = t, Dl = l;
    else {
      if (l === null)
        throw tl.alternate === null ? Error(o(467)) : Error(o(310));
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
  function jn(l) {
    var t = Gn;
    return Gn += 1, Va === null && (Va = []), l = hs(Va, l, t), t = tl, (st === null ? t.memoizedState : st.next) === null && (t = t.alternate, B.H = t === null || t.memoizedState === null ? cr : or), l;
  }
  function wf(l) {
    if (l !== null && typeof l == "object") {
      if (typeof l.then == "function") return jn(l);
      if (l.$$typeof === D) return;
      if (l.$$typeof === Kl) return _t(l);
    }
    throw Error(o(438, String(l)));
  }
  function Yc(l) {
    var t = null, u = tl.updateQueue;
    if (u !== null && (t = u.memoCache), t == null) {
      var e = tl.alternate;
      e !== null && (e = e.updateQueue, e !== null && (e = e.memoCache, e != null && (t = {
        data: e.data.map(function(a) {
          return a.slice();
        }),
        index: 0
      })));
    }
    if (t == null && (t = { data: [], index: 0 }), u === null && (u = Ff(), tl.updateQueue = u), u.memoCache = t, u = t.data[t.index], u === void 0)
      for (u = t.data[t.index] = Array(l), e = 0; e < l; e++)
        u[e] = Fu;
    return t.index++, u;
  }
  function ce(l, t) {
    return typeof t == "function" ? t(l) : t;
  }
  function Wf(l) {
    var t = et();
    return xc(t, Dl, l);
  }
  function xc(l, t, u) {
    var e = l.queue;
    if (e === null) throw Error(o(311));
    e.lastRenderedReducer = u;
    var a = l.baseQueue, n = e.pending;
    if (n !== null) {
      if (a !== null) {
        var f = a.next;
        a.next = n.next, n.next = f;
      }
      t.baseQueue = a = n, e.pending = null;
    }
    if (n = l.baseState, a === null) l.memoizedState = n;
    else {
      t = a.next;
      var c = f = null, v = null, S = t, A = !1;
      do {
        var z = S.lane & -536870913;
        if (z !== S.lane ? (rl & z) === z : (ie & z) === z) {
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
            }), z === ca && (A = !0);
          else if ((ie & g) === g) {
            S = S.next, g === ca && (A = !0);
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
            }, v === null ? (c = v = z, f = n) : v = v.next = z, tl.lanes |= g, xe |= g;
          z = S.action, ma && u(n, z), n = S.hasEagerState ? S.eagerState : u(n, z);
        } else
          g = {
            lane: z,
            revertLane: S.revertLane,
            gesture: S.gesture,
            action: S.action,
            hasEagerState: S.hasEagerState,
            eagerState: S.eagerState,
            next: null
          }, v === null ? (c = v = g, f = n) : v = v.next = g, tl.lanes |= z, xe |= z;
        S = S.next;
      } while (S !== null && S !== t);
      if (v === null ? f = n : v.next = c, !Pt(n, l.memoizedState) && (rt = !0, A && (u = Ga, u !== null)))
        throw u;
      l.memoizedState = n, l.baseState = f, l.baseQueue = v, e.lastRenderedState = n;
    }
    return a === null && (e.lanes = 0), [l.memoizedState, e.dispatch];
  }
  function qc(l) {
    var t = et(), u = t.queue;
    if (u === null) throw Error(o(311));
    u.lastRenderedReducer = l;
    var e = u.dispatch, a = u.pending, n = t.memoizedState;
    if (a !== null) {
      u.pending = null;
      var f = a = a.next;
      do
        n = l(n, f.action), f = f.next;
      while (f !== a);
      Pt(n, t.memoizedState) || (rt = !0), t.memoizedState = n, t.baseQueue === null && (t.baseState = n), u.lastRenderedState = n;
    }
    return [n, e];
  }
  function Rs(l, t, u) {
    var e = tl, a = et(), n = al;
    if (n) {
      if (u === void 0) throw Error(o(407));
      u = u();
    } else u = t();
    var f = !Pt(
      (Dl || a).memoizedState,
      u
    );
    if (f && (a.memoizedState = u, rt = !0), a = a.queue, jc(Us.bind(null, e, a, l), [
      l
    ]), l = a.getSnapshot !== t || f || st !== null && (st.memoizedState.tag & 1) !== 0, Za(
      l ? 9 : 8,
      { destroy: void 0 },
      Cs.bind(null, e, a, u, t),
      null
    ), l) {
      if (e.flags |= 2048, Ul === null) throw Error(o(349));
      n || (ie & 127) !== 0 || Ns(e, t, u);
    }
    return u;
  }
  function Ns(l, t, u) {
    l.flags |= 16384, l = { getSnapshot: t, value: u }, t = tl.updateQueue, t === null ? (t = Ff(), tl.updateQueue = t, t.stores = [l]) : (u = t.stores, u === null ? t.stores = [l] : u.push(l));
  }
  function Cs(l, t, u, e) {
    t.value = u, t.getSnapshot = e, Hs(t) && Bs(l);
  }
  function Us(l, t, u) {
    return u(function() {
      Hs(t) && Bs(l);
    });
  }
  function Hs(l) {
    var t = l.getSnapshot;
    l = l.value;
    try {
      var u = t();
      return !Pt(l, u);
    } catch {
      return !0;
    }
  }
  function Bs(l) {
    var t = ua(l, 2);
    t !== null && wt(t, l, 2);
  }
  function Xc(l) {
    var t = qt();
    if (typeof l == "function") {
      var u = l;
      if (l = u(), ma) {
        C(!0);
        try {
          u();
        } finally {
          C(!1);
        }
      }
    }
    return t.memoizedState = t.baseState = l, t.queue = {
      pending: null,
      lanes: 0,
      dispatch: null,
      lastRenderedReducer: ce,
      lastRenderedState: l
    }, t;
  }
  function ps(l, t, u, e) {
    return l.baseState = u, xc(
      l,
      Dl,
      typeof e == "function" ? e : ce
    );
  }
  function jm(l, t, u, e, a) {
    if (kf(l)) throw Error(o(485));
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
      B.T !== null ? u(!0) : n.isTransition = !1, e(n), u = t.pending, u === null ? (n.next = t.pending = n, Ys(t, n)) : (n.next = u.next, t.pending = u.next = n);
    }
  }
  function Ys(l, t) {
    var u = t.action, e = t.payload, a = l.state;
    if (t.isTransition) {
      var n = B.T, f = {};
      f.types = n !== null ? n.types : null, B.T = f;
      try {
        var c = u(a, e), v = B.S;
        v !== null && v(f, c), xs(l, t, c);
      } catch (S) {
        Gc(l, t, S);
      } finally {
        n !== null && f.types !== null && (n.types = f.types), B.T = n;
      }
    } else
      try {
        n = u(a, e), xs(l, t, n);
      } catch (S) {
        Gc(l, t, S);
      }
  }
  function xs(l, t, u) {
    u !== null && typeof u == "object" && typeof u.then == "function" ? u.then(
      function(e) {
        qs(l, t, e);
      },
      function(e) {
        return Gc(l, t, e);
      }
    ) : qs(l, t, u);
  }
  function qs(l, t, u) {
    t.status = "fulfilled", t.value = u, Xs(t), l.state = u, t = l.pending, t !== null && (u = t.next, u === t ? l.pending = null : (u = u.next, t.next = u, Ys(l, u)));
  }
  function Gc(l, t, u) {
    var e = l.pending;
    if (l.pending = null, e !== null) {
      e = e.next;
      do
        t.status = "rejected", t.reason = u, Xs(t), t = t.next;
      while (t !== e);
    }
    l.action = null;
  }
  function Xs(l) {
    l = l.listeners;
    for (var t = 0; t < l.length; t++) (0, l[t])();
  }
  function Gs(l, t) {
    return t;
  }
  function js(l, t) {
    if (al) {
      var u = Ul.formState;
      if (u !== null) {
        l: {
          var e = tl;
          if (al) {
            if (pl) {
              t: {
                for (var a = pl, n = du; a.nodeType !== 8; ) {
                  if (!n) {
                    a = null;
                    break t;
                  }
                  if (a = gu(
                    a.nextSibling
                  ), a === null) {
                    a = null;
                    break t;
                  }
                }
                n = a.data, a = n === "F!" || n === "F" ? a : null;
              }
              if (a) {
                pl = gu(
                  a.nextSibling
                ), e = a.data === "F!";
                break l;
              }
            }
            ze(e);
          }
          e = !1;
        }
        e && (t = u[0]);
      }
    }
    return u = qt(), u.memoizedState = u.baseState = t, e = {
      pending: null,
      lanes: 0,
      dispatch: null,
      lastRenderedReducer: Gs,
      lastRenderedState: t
    }, u.queue = e, u = nr.bind(
      null,
      tl,
      e
    ), e.dispatch = u, e = Xc(!1), n = Kc.bind(
      null,
      tl,
      !1,
      e.queue
    ), e = qt(), a = {
      state: t,
      dispatch: null,
      action: l,
      pending: null
    }, e.queue = a, u = jm.bind(
      null,
      tl,
      a,
      n,
      u
    ), a.dispatch = u, e.memoizedState = l, [t, u, !1];
  }
  function Ls(l) {
    var t = et();
    return Qs(t, Dl, l);
  }
  function Qs(l, t, u) {
    if (t = xc(
      l,
      t,
      Gs
    )[0], l = Wf(ce)[0], typeof t == "object" && t !== null && typeof t.then == "function")
      try {
        var e = jn(t);
      } catch (f) {
        throw f === ja ? Gf : f;
      }
    else e = t;
    t = et();
    var a = t.queue, n = a.dispatch;
    return u !== t.memoizedState && (tl.flags |= 2048, Za(
      9,
      { destroy: void 0 },
      Lm.bind(null, a, u),
      null
    )), [e, n, l];
  }
  function Lm(l, t) {
    l.action = t;
  }
  function Vs(l) {
    var t = et(), u = Dl;
    if (u !== null)
      return Qs(t, u, l);
    et(), t = t.memoizedState, u = et();
    var e = u.queue.dispatch;
    return u.memoizedState = l, [t, e, !1];
  }
  function Za(l, t, u, e) {
    return l = { tag: l, create: u, deps: e, inst: t, next: null }, t = tl.updateQueue, t === null && (t = Ff(), tl.updateQueue = t), u = t.lastEffect, u === null ? t.lastEffect = l.next = l : (e = u.next, u.next = l, l.next = e, t.lastEffect = l), l;
  }
  function Zs() {
    return et().memoizedState;
  }
  function $f(l, t, u, e) {
    var a = qt();
    tl.flags |= l, a.memoizedState = Za(
      1 | t,
      { destroy: void 0 },
      u,
      e === void 0 ? null : e
    );
  }
  function If(l, t, u, e) {
    var a = et();
    e = e === void 0 ? null : e;
    var n = a.memoizedState.inst;
    Dl !== null && e !== null && Cc(e, Dl.memoizedState.deps) ? a.memoizedState = Za(t, n, u, e) : (tl.flags |= l, a.memoizedState = Za(
      1 | t,
      n,
      u,
      e
    ));
  }
  function Ks(l, t) {
    $f(8390656, 8, l, t);
  }
  function jc(l, t) {
    If(2048, 8, l, t);
  }
  function Qm(l) {
    tl.flags |= 4;
    var t = tl.updateQueue;
    if (t === null)
      t = Ff(), tl.updateQueue = t, t.events = [l];
    else {
      var u = t.events;
      u === null ? t.events = [l] : u.push(l);
    }
  }
  function Js(l) {
    var t = et().memoizedState;
    return Qm({ ref: t, nextImpl: l }), function() {
      if ((Tl & 2) !== 0) throw Error(o(440));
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
      var u = t(l);
      return function() {
        typeof u == "function" ? u() : t(null);
      };
    }
    if (t != null)
      return l = l(), t.current = l, function() {
        t.current = null;
      };
  }
  function $s(l, t, u) {
    u = u != null ? u.concat([l]) : null, If(4, 4, Ws.bind(null, t, l), u);
  }
  function Lc() {
  }
  function Is(l, t) {
    var u = et();
    t = t === void 0 ? null : t;
    var e = u.memoizedState;
    return t !== null && Cc(t, e[1]) ? e[0] : (u.memoizedState = [l, t], l);
  }
  function ks(l, t) {
    var u = et();
    t = t === void 0 ? null : t;
    var e = u.memoizedState;
    if (t !== null && Cc(t, e[1]))
      return e[0];
    if (e = l(), ma) {
      C(!0);
      try {
        l();
      } finally {
        C(!1);
      }
    }
    return u.memoizedState = [e, t], e;
  }
  function Qc(l, t, u) {
    return u === void 0 || (ie & 1073741824) !== 0 && (rl & 261930) === 0 ? l.memoizedState = t : (l.memoizedState = u, l = cv(), tl.lanes |= l, xe |= l, u);
  }
  function Ps(l, t, u, e) {
    return Pt(u, t) ? u : Ce.current !== null ? (l = Qc(l, u, e), Pt(l, t) || (rt = !0), l) : (ie & 106) === 0 || (ie & 1073741824) !== 0 && (rl & 261930) === 0 ? (rt = !0, l.memoizedState = u) : (l = cv(), tl.lanes |= l, xe |= l, t);
  }
  function lr(l, t, u, e, a) {
    var n = J.p;
    J.p = n !== 0 && 8 > n ? n : 8;
    var f = B.T, c = {};
    c.types = f !== null ? f.types : null, B.T = c, Kc(l, !1, t, u);
    try {
      var v = a(), S = B.S;
      if (S !== null && S(c, v), v !== null && typeof v == "object" && typeof v.then == "function") {
        var A = qm(
          v,
          e
        );
        Ln(
          l,
          t,
          A,
          au(l)
        );
      } else
        Ln(
          l,
          t,
          e,
          au(l)
        );
    } catch (z) {
      Ln(
        l,
        t,
        { then: function() {
        }, status: "rejected", reason: z },
        au()
      );
    } finally {
      J.p = n, f !== null && c.types !== null && (f.types = c.types), B.T = f;
    }
  }
  function Vm() {
  }
  function Vc(l, t, u, e) {
    if (l.tag !== 5) throw Error(o(476));
    var a = tr(l).queue;
    lr(
      l,
      a,
      t,
      $t,
      u === null ? Vm : function() {
        return ur(l), u(e);
      }
    );
  }
  function tr(l) {
    var t = l.memoizedState;
    if (t !== null) return t;
    t = {
      memoizedState: $t,
      baseState: $t,
      baseQueue: null,
      queue: {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: ce,
        lastRenderedState: $t
      },
      next: null
    };
    var u = {};
    return t.next = {
      memoizedState: u,
      baseState: u,
      baseQueue: null,
      queue: {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: ce,
        lastRenderedState: u
      },
      next: null
    }, l.memoizedState = t, l = l.alternate, l !== null && (l.memoizedState = t), t;
  }
  function ur(l) {
    var t = tr(l);
    t.next === null && (t = l.alternate.memoizedState), Ln(
      l,
      t.next.queue,
      {},
      au()
    );
  }
  function Zc() {
    return _t(sn);
  }
  function er() {
    return et().memoizedState;
  }
  function ar() {
    return et().memoizedState;
  }
  function Zm(l) {
    for (var t = l.return; t !== null; ) {
      switch (t.tag) {
        case 24:
        case 3:
          var u = au();
          l = Re(u);
          var e = Ne(t, l, u);
          e !== null && (wt(e, t, u), Yn(e, t, u)), t = { cache: Sc() }, l.payload = t;
          return;
      }
      t = t.return;
    }
  }
  function Km(l, t, u) {
    var e = au();
    u = {
      lane: e,
      revertLane: 0,
      gesture: null,
      action: u,
      hasEagerState: !1,
      eagerState: null,
      next: null
    }, kf(l) ? fr(t, u) : (u = oc(l, t, u, e), u !== null && (wt(u, l, e), ir(u, t, e)));
  }
  function nr(l, t, u) {
    var e = au();
    Ln(l, t, u, e);
  }
  function Ln(l, t, u, e) {
    var a = {
      lane: e,
      revertLane: 0,
      gesture: null,
      action: u,
      hasEagerState: !1,
      eagerState: null,
      next: null
    };
    if (kf(l)) fr(t, a);
    else {
      var n = l.alternate;
      if (l.lanes === 0 && (n === null || n.lanes === 0) && (n = t.lastRenderedReducer, n !== null))
        try {
          var f = t.lastRenderedState, c = n(f, u);
          if (a.hasEagerState = !0, a.eagerState = c, Pt(c, f))
            return Nf(l, t, a, 0), Ul === null && Rf(), !1;
        } catch {
        } finally {
        }
      if (u = oc(l, t, a, e), u !== null)
        return wt(u, l, e), ir(u, t, e), !0;
    }
    return !1;
  }
  function Kc(l, t, u, e) {
    if (e = {
      lane: 2,
      revertLane: Y0(),
      gesture: null,
      action: e,
      hasEagerState: !1,
      eagerState: null,
      next: null
    }, kf(l)) {
      if (t) throw Error(o(479));
    } else
      t = oc(
        l,
        u,
        e,
        2
      ), t !== null && wt(t, l, 2);
  }
  function kf(l) {
    var t = l.alternate;
    return l === tl || t !== null && t === tl;
  }
  function fr(l, t) {
    Qa = Kf = !0;
    var u = l.pending;
    u === null ? t.next = t : (t.next = u.next, u.next = t), l.pending = t;
  }
  function ir(l, t, u) {
    if ((u & 4194048) !== 0) {
      var e = t.lanes;
      e &= l.pendingLanes, u |= e, t.lanes = u, Qt(l, u);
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
    useImperativeHandle: function(l, t, u) {
      u = u != null ? u.concat([l]) : null, $f(
        4194308,
        4,
        Ws.bind(null, t, l),
        u
      );
    },
    useLayoutEffect: function(l, t) {
      return $f(4194308, 4, l, t);
    },
    useInsertionEffect: function(l, t) {
      $f(4, 2, l, t);
    },
    useMemo: function(l, t) {
      var u = qt();
      t = t === void 0 ? null : t;
      var e = l();
      if (ma) {
        C(!0);
        try {
          l();
        } finally {
          C(!1);
        }
      }
      return u.memoizedState = [e, t], e;
    },
    useReducer: function(l, t, u) {
      var e = qt();
      if (u !== void 0) {
        var a = u(t);
        if (ma) {
          C(!0);
          try {
            u(t);
          } finally {
            C(!1);
          }
        }
      } else a = t;
      return e.memoizedState = e.baseState = a, l = {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: l,
        lastRenderedState: a
      }, e.queue = l, l = l.dispatch = Km.bind(
        null,
        tl,
        l
      ), [e.memoizedState, l];
    },
    useRef: function(l) {
      var t = qt();
      return l = { current: l }, t.memoizedState = l;
    },
    useState: function(l) {
      l = Xc(l);
      var t = l.queue, u = nr.bind(null, tl, t);
      return t.dispatch = u, [l.memoizedState, u];
    },
    useDebugValue: Lc,
    useDeferredValue: function(l, t) {
      var u = qt();
      return Qc(u, l, t);
    },
    useTransition: function() {
      var l = Xc(!1);
      return l = lr.bind(
        null,
        tl,
        l.queue,
        !0,
        !1
      ), qt().memoizedState = l, [!1, l];
    },
    useSyncExternalStore: function(l, t, u) {
      var e = tl, a = qt();
      if (al) {
        if (u === void 0)
          throw Error(o(407));
        u = u();
      } else {
        if (u = t(), Ul === null)
          throw Error(o(349));
        (rl & 127) !== 0 || Ns(e, t, u);
      }
      a.memoizedState = u;
      var n = { value: u, getSnapshot: t };
      return a.queue = n, Ks(Us.bind(null, e, n, l), [
        l
      ]), e.flags |= 2048, Za(
        9,
        { destroy: void 0 },
        Cs.bind(
          null,
          e,
          n,
          u,
          t
        ),
        null
      ), u;
    },
    useId: function() {
      var l = qt(), t = Ul.identifierPrefix;
      if (al) {
        var u = qu, e = xu;
        u = (e & ~(1 << 32 - I(e) - 1)).toString(32) + u, t = "_" + t + "R_" + u, u = Jf++, 0 < u && (t += "H" + u.toString(32)), t += "_";
      } else
        u = Xm++, t = "_" + t + "r_" + u.toString(32) + "_";
      return l.memoizedState = t;
    },
    useHostTransitionStatus: Zc,
    useFormState: js,
    useActionState: js,
    useOptimistic: function(l) {
      var t = qt();
      t.memoizedState = t.baseState = l;
      var u = {
        pending: null,
        lanes: 0,
        dispatch: null,
        lastRenderedReducer: null,
        lastRenderedState: null
      };
      return t.queue = u, t = Kc.bind(
        null,
        tl,
        !0,
        u
      ), u.dispatch = t, [l, t];
    },
    useMemoCache: Yc,
    useCacheRefresh: function() {
      return qt().memoizedState = Zm.bind(
        null,
        tl
      );
    },
    useEffectEvent: function(l) {
      var t = qt(), u = { impl: l };
      return t.memoizedState = u, function() {
        if ((Tl & 2) !== 0)
          throw Error(o(440));
        return u.impl.apply(void 0, arguments);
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
      return Wf(ce);
    },
    useDebugValue: Lc,
    useDeferredValue: function(l, t) {
      var u = et();
      return Ps(
        u,
        Dl.memoizedState,
        l,
        t
      );
    },
    useTransition: function() {
      var l = Wf(ce)[0], t = et().memoizedState;
      return [
        typeof l == "boolean" ? l : jn(l),
        t
      ];
    },
    useSyncExternalStore: Rs,
    useId: er,
    useHostTransitionStatus: Zc,
    useFormState: Ls,
    useActionState: Ls,
    useOptimistic: function(l, t) {
      var u = et();
      return ps(u, Dl, l, t);
    },
    useMemoCache: Yc,
    useCacheRefresh: ar,
    useEffectEvent: Js
  }, Jm = {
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
      return qc(ce);
    },
    useDebugValue: Lc,
    useDeferredValue: function(l, t) {
      var u = et();
      return Dl === null ? Qc(u, l, t) : Ps(
        u,
        Dl.memoizedState,
        l,
        t
      );
    },
    useTransition: function() {
      var l = qc(ce)[0], t = et().memoizedState;
      return [
        typeof l == "boolean" ? l : jn(l),
        t
      ];
    },
    useSyncExternalStore: Rs,
    useId: er,
    useHostTransitionStatus: Zc,
    useFormState: Vs,
    useActionState: Vs,
    useOptimistic: function(l, t) {
      var u = et();
      return Dl !== null ? ps(u, Dl, l, t) : (u.baseState = l, [l, u.queue.dispatch]);
    },
    useMemoCache: Yc,
    useCacheRefresh: ar,
    useEffectEvent: Js
  };
  function Jc(l, t, u, e) {
    t = l.memoizedState, u = u(e, t), u = u == null ? t : P({}, t, u), l.memoizedState = u, l.lanes === 0 && (l.updateQueue.baseState = u);
  }
  var Fc = {
    enqueueSetState: function(l, t, u) {
      l = l._reactInternals;
      var e = au(), a = Re(e);
      a.payload = t, u != null && (a.callback = u), t = Ne(l, a, e), t !== null && (wt(t, l, e), Yn(t, l, e));
    },
    enqueueReplaceState: function(l, t, u) {
      l = l._reactInternals;
      var e = au(), a = Re(e);
      a.tag = 1, a.payload = t, u != null && (a.callback = u), t = Ne(l, a, e), t !== null && (wt(t, l, e), Yn(t, l, e));
    },
    enqueueForceUpdate: function(l, t) {
      l = l._reactInternals;
      var u = au(), e = Re(u);
      e.tag = 2, t != null && (e.callback = t), t = Ne(l, e, u), t !== null && (wt(t, l, u), Yn(t, l, u));
    }
  };
  function sr(l, t, u, e, a, n, f) {
    return l = l.stateNode, typeof l.shouldComponentUpdate == "function" ? l.shouldComponentUpdate(e, n, f) : t.prototype && t.prototype.isPureReactComponent ? !Dn(u, e) || !Dn(a, n) : !0;
  }
  function rr(l, t, u, e) {
    l = t.state, typeof t.componentWillReceiveProps == "function" && t.componentWillReceiveProps(u, e), typeof t.UNSAFE_componentWillReceiveProps == "function" && t.UNSAFE_componentWillReceiveProps(u, e), t.state !== l && Fc.enqueueReplaceState(t, t.state, null);
  }
  function da(l, t) {
    var u = t;
    if ("ref" in t) {
      u = {};
      for (var e in t)
        e !== "ref" && (u[e] = t[e]);
    }
    if (l = l.defaultProps) {
      u === t && (u = P({}, u));
      for (var a in l)
        u[a] === void 0 && (u[a] = l[a]);
    }
    return u;
  }
  function vr(l) {
    Df(l);
  }
  function mr(l) {
    console.error(l);
  }
  function dr(l) {
    Df(l);
  }
  function li(l, t) {
    try {
      var u = l.onUncaughtError;
      u(t.value, { componentStack: t.stack });
    } catch (e) {
      setTimeout(function() {
        throw e;
      });
    }
  }
  function yr(l, t, u) {
    try {
      var e = l.onCaughtError;
      e(u.value, {
        componentStack: u.stack,
        errorBoundary: t.tag === 1 ? t.stateNode : null
      });
    } catch (a) {
      setTimeout(function() {
        throw a;
      });
    }
  }
  function wc(l, t, u) {
    return u = Re(u), u.tag = 3, u.payload = { element: null }, u.callback = function() {
      li(l, t);
    }, u;
  }
  function gr(l) {
    return l = Re(l), l.tag = 3, l;
  }
  function hr(l, t, u, e) {
    var a = u.type.getDerivedStateFromError;
    if (typeof a == "function") {
      var n = e.value;
      l.payload = function() {
        return a(n);
      }, l.callback = function() {
        yr(t, u, e);
      };
    }
    var f = u.stateNode;
    f !== null && typeof f.componentDidCatch == "function" && (l.callback = function() {
      yr(t, u, e), typeof a != "function" && (qe === null ? qe = /* @__PURE__ */ new Set([this]) : qe.add(this));
      var c = e.stack;
      this.componentDidCatch(e.value, {
        componentStack: c !== null ? c : ""
      });
    });
  }
  function Fm(l, t, u, e, a) {
    if (u.flags |= 32768, e !== null && typeof e == "object" && typeof e.then == "function") {
      if (t = u.alternate, t !== null && fa(
        t,
        u,
        a,
        !0
      ), u = zt.current, u !== null) {
        switch (u.tag) {
          case 31:
          case 13:
          case 19:
            return Ht === null ? Ai() : u.alternate === null && Il === 0 && (Il = 3), u.flags &= -257, u.flags |= 65536, u.lanes = a, e === jf ? u.flags |= 16384 : (t = u.updateQueue, t === null ? u.updateQueue = /* @__PURE__ */ new Set([e]) : t.add(e), H0(l, e, a)), !1;
          case 22:
            return u.flags |= 65536, e === jf ? u.flags |= 16384 : (t = u.updateQueue, t === null ? (t = {
              transitions: null,
              markerInstances: null,
              retryQueue: /* @__PURE__ */ new Set([e])
            }, u.updateQueue = t) : (u = t.retryQueue, u === null ? t.retryQueue = /* @__PURE__ */ new Set([e]) : u.add(e)), H0(l, e, a)), !1;
        }
        throw Error(o(435, u.tag));
      }
      return H0(l, e, a), Ai(), !1;
    }
    if (al)
      return t = zt.current, t !== null ? ((t.flags & 65536) === 0 && (t.flags |= 256), t.flags |= 65536, t.lanes = a, e !== dc && (l = Error(o(422), { cause: e }), Cn(ru(l, u)))) : (e !== dc && (t = Error(o(423), {
        cause: e
      }), Cn(
        ru(t, u)
      )), l = l.current.alternate, l.flags |= 65536, a &= -a, l.lanes |= a, e = ru(e, u), a = wc(
        l.stateNode,
        e,
        a
      ), zc(l, a), Il !== 4 && (Il = 2)), !1;
    var n = Error(o(520), { cause: e });
    if (n = ru(n, u), Wn === null ? Wn = [n] : Wn.push(n), Il !== 4 && (Il = 2), t === null) return !0;
    e = ru(e, u), u = t;
    do {
      switch (u.tag) {
        case 3:
          return u.flags |= 65536, l = a & -a, u.lanes |= l, l = wc(u.stateNode, e, l), zc(u, l), !1;
        case 1:
          if (t = u.type, n = u.stateNode, (u.flags & 128) === 0 && (typeof t.getDerivedStateFromError == "function" || n !== null && typeof n.componentDidCatch == "function" && (qe === null || !qe.has(n))))
            return u.flags |= 65536, a &= -a, u.lanes |= a, a = gr(a), hr(
              a,
              l,
              u,
              e
            ), zc(u, a), !1;
          break;
        case 22:
          if (u.memoizedState !== null)
            return u.flags |= 65536, !1;
      }
      u = u.return;
    } while (u !== null);
    return !1;
  }
  var Wc = Error(o(461)), rt = !1;
  function ht(l, t, u, e) {
    t.child = l === null ? As(t, null, u, e) : va(
      t,
      l.child,
      u,
      e
    );
  }
  function Sr(l, t, u, e, a) {
    u = u.render;
    var n = t.ref;
    if ("ref" in e) {
      var f = {};
      for (var c in e)
        c !== "ref" && (f[c] = e[c]);
    } else f = e;
    return ia(t), e = Uc(
      l,
      t,
      u,
      f,
      n,
      a
    ), c = Hc(), l !== null && !rt ? (Bc(l, t, a), oe(l, t, a)) : (al && c && Bf(t), t.flags |= 1, ht(l, t, e, a), t.child);
  }
  function Er(l, t, u, e, a) {
    if (l === null) {
      var n = u.type;
      return typeof n == "function" && !sc(n) && n.defaultProps === void 0 && u.compare === null ? (t.tag = 15, t.type = n, Tr(
        l,
        t,
        n,
        e,
        a
      )) : (l = Uf(
        u.type,
        null,
        e,
        t,
        t.mode,
        a
      ), l.ref = t.ref, l.return = t, t.child = l);
    }
    if (n = l.child, !e0(l, a)) {
      var f = n.memoizedProps;
      if (u = u.compare, u = u !== null ? u : Dn, u(f, e) && l.ref === t.ref)
        return oe(l, t, a);
    }
    return t.flags |= 1, l = ee(n, e), l.ref = t.ref, l.return = t, t.child = l;
  }
  function Tr(l, t, u, e, a) {
    if (l !== null) {
      var n = l.memoizedProps;
      if (Dn(n, e) && l.ref === t.ref)
        if (rt = !1, t.pendingProps = e = n, e0(l, a))
          (l.flags & 131072) !== 0 && (rt = !0);
        else
          return t.lanes = l.lanes, oe(l, t, a);
    }
    return $c(
      l,
      t,
      u,
      e,
      a
    );
  }
  function Ar(l, t, u, e) {
    var a = e.children, n = l !== null ? l.memoizedState : null;
    if (l === null && t.stateNode === null && (t.stateNode = {
      _visibility: 1,
      _pendingMarkers: null,
      _retryCache: null,
      _transitions: null
    }), e.mode === "hidden") {
      if ((t.flags & 128) !== 0) {
        if (n = n !== null ? n.baseLanes | u : u, l !== null) {
          for (e = t.child = l.child, a = 0; e !== null; )
            a = a | e.lanes | e.childLanes, e = e.sibling;
          e = a & ~n;
        } else e = 0, t.child = null;
        return br(
          l,
          t,
          n,
          u,
          e
        );
      }
      if ((u & 536870912) !== 0)
        t.memoizedState = { baseLanes: 0, cachePool: null }, l !== null && Xf(
          t,
          n !== null ? n.cachePool : null
        ), n !== null ? zs(t, n) : Mc(), Os(t);
      else
        return e = t.lanes = 536870912, br(
          l,
          t,
          n !== null ? n.baseLanes | u : u,
          u,
          e
        );
    } else
      n !== null ? (Xf(t, n.cachePool), zs(t, n), He(), t.memoizedState = null) : (l !== null && Xf(t, null), Mc(), He());
    return ht(l, t, a, u), t.child;
  }
  function Qn(l, t) {
    return l !== null && l.tag === 22 || t.stateNode !== null || (t.stateNode = {
      _visibility: 1,
      _pendingMarkers: null,
      _retryCache: null,
      _transitions: null
    }), t.sibling;
  }
  function br(l, t, u, e, a) {
    var n = Tc();
    return n = n === null ? null : { parent: ot._currentValue, pool: n }, t.memoizedState = {
      baseLanes: u,
      cachePool: n
    }, l !== null && Xf(t, null), Mc(), Os(t), l !== null && fa(l, t, e, !0), t.childLanes = a, null;
  }
  function ti(l, t) {
    return t = ui(
      { mode: t.mode, children: t.children },
      l.mode
    ), t.ref = l.ref, l.child = t, t.return = l, t;
  }
  function _r(l, t, u) {
    return va(t, l.child, null, u), l = ti(t, t.pendingProps), l.flags |= 2, lu(t), t.memoizedState = null, l;
  }
  function wm(l, t, u) {
    var e = t.pendingProps, a = (t.flags & 128) !== 0;
    if (t.flags &= -129, l === null) {
      if (al) {
        if (e.mode === "hidden")
          return l = ti(t, e), t.lanes = 536870912, l.memoizedState = { baseLanes: 0, cachePool: null }, Qn(null, l);
        if (Rc(t), (l = pl) ? (l = Wv(
          l,
          du
        ), l = l !== null && l.data === "&" ? l : null, l !== null && (t.memoizedState = {
          dehydrated: l,
          treeContext: be !== null ? { id: xu, overflow: qu } : null,
          retryLane: 536870912,
          hydrationErrors: null
        }, u = fs(l), u.return = t, t.child = u, St = t, pl = null)) : l = null, l === null) throw ze(t);
        return t.lanes = 536870912, null;
      }
      return ti(t, e);
    }
    var n = l.memoizedState;
    if (n !== null) {
      var f = n.dehydrated;
      if (Rc(t), a)
        if (t.flags & 256)
          t.flags &= -257, t = _r(
            l,
            t,
            u
          );
        else if (t.memoizedState !== null)
          t.child = l.child, t.flags |= 128, t = null;
        else throw Error(o(558));
      else if (rt || fa(l, t, u, !1), a = (u & l.childLanes) !== 0, rt || a) {
        if (Ce.current === null) {
          if (e = Ul, e !== null && (f = wl(e, u), f !== 0 && f !== n.retryLane))
            throw n.retryLane = f, ua(l, f), wt(e, l, f), Wc;
          Ai();
        }
        t = _r(
          l,
          t,
          u
        );
      } else
        l = n.treeContext, pl = gu(f.nextSibling), St = t, al = !0, _e = null, du = !1, l !== null && os(t, l), t = ti(t, e), t.flags |= 134221824;
      return t;
    }
    return l = ee(l.child, {
      mode: e.mode,
      children: e.children
    }), l.ref = t.ref, t.child = l, l.return = t, l;
  }
  function Ka(l, t) {
    var u = t.ref;
    if (u === null)
      l !== null && l.ref !== null && (t.flags |= 4194816);
    else {
      if (typeof u != "function" && typeof u != "object")
        throw Error(o(284));
      (l === null || l.ref !== u) && (t.flags |= 4194816);
    }
  }
  function $c(l, t, u, e, a) {
    return ia(t), u = Uc(
      l,
      t,
      u,
      e,
      void 0,
      a
    ), e = Hc(), l !== null && !rt ? (Bc(l, t, a), oe(l, t, a)) : (al && e && Bf(t), t.flags |= 1, ht(l, t, u, a), t.child);
  }
  function zr(l, t, u, e, a, n) {
    return ia(t), t.updateQueue = null, u = Ds(
      t,
      e,
      u,
      a
    ), Ms(l), e = Hc(), l !== null && !rt ? (Bc(l, t, n), oe(l, t, n)) : (al && e && Bf(t), t.flags |= 1, ht(l, t, u, n), t.child);
  }
  function Or(l, t, u, e, a) {
    if (ia(t), t.stateNode === null) {
      var n = Ya, f = u.contextType;
      typeof f == "object" && f !== null && (n = _t(f)), n = new u(e, n), t.memoizedState = n.state !== null && n.state !== void 0 ? n.state : null, n.updater = Fc, t.stateNode = n, n._reactInternals = t, n = t.stateNode, n.props = e, n.state = t.memoizedState, n.refs = {}, bc(t), f = u.contextType, n.context = typeof f == "object" && f !== null ? _t(f) : Ya, n.state = t.memoizedState, f = u.getDerivedStateFromProps, typeof f == "function" && (Jc(
        t,
        u,
        f,
        e
      ), n.state = t.memoizedState), typeof u.getDerivedStateFromProps == "function" || typeof n.getSnapshotBeforeUpdate == "function" || typeof n.UNSAFE_componentWillMount != "function" && typeof n.componentWillMount != "function" || (f = n.state, typeof n.componentWillMount == "function" && n.componentWillMount(), typeof n.UNSAFE_componentWillMount == "function" && n.UNSAFE_componentWillMount(), f !== n.state && Fc.enqueueReplaceState(n, n.state, null), qn(t, e, n, a), xn(), n.state = t.memoizedState), typeof n.componentDidMount == "function" && (t.flags |= 4194308), e = !0;
    } else if (l === null) {
      n = t.stateNode;
      var c = t.memoizedProps, v = da(u, c);
      n.props = v;
      var S = n.context, A = u.contextType;
      f = Ya, typeof A == "object" && A !== null && (f = _t(A));
      var z = u.getDerivedStateFromProps;
      A = typeof z == "function" || typeof n.getSnapshotBeforeUpdate == "function", c = t.pendingProps !== c, A || typeof n.UNSAFE_componentWillReceiveProps != "function" && typeof n.componentWillReceiveProps != "function" || (c || S !== f) && rr(
        t,
        n,
        e,
        f
      ), De = !1;
      var g = t.memoizedState;
      n.state = g, qn(t, e, n, a), xn(), S = t.memoizedState, c || g !== S || De ? (typeof z == "function" && (Jc(
        t,
        u,
        z,
        e
      ), S = t.memoizedState), (v = De || sr(
        t,
        u,
        v,
        e,
        g,
        S,
        f
      )) ? (A || typeof n.UNSAFE_componentWillMount != "function" && typeof n.componentWillMount != "function" || (typeof n.componentWillMount == "function" && n.componentWillMount(), typeof n.UNSAFE_componentWillMount == "function" && n.UNSAFE_componentWillMount()), typeof n.componentDidMount == "function" && (t.flags |= 4194308)) : (typeof n.componentDidMount == "function" && (t.flags |= 4194308), t.memoizedProps = e, t.memoizedState = S), n.props = e, n.state = S, n.context = f, e = v) : (typeof n.componentDidMount == "function" && (t.flags |= 4194308), e = !1);
    } else {
      n = t.stateNode, _c(l, t), f = t.memoizedProps, A = da(u, f), n.props = A, z = t.pendingProps, g = n.context, S = u.contextType, v = Ya, typeof S == "object" && S !== null && (v = _t(S)), c = u.getDerivedStateFromProps, (S = typeof c == "function" || typeof n.getSnapshotBeforeUpdate == "function") || typeof n.UNSAFE_componentWillReceiveProps != "function" && typeof n.componentWillReceiveProps != "function" || (f !== z || g !== v) && rr(
        t,
        n,
        e,
        v
      ), De = !1, g = t.memoizedState, n.state = g, qn(t, e, n, a), xn();
      var T = t.memoizedState;
      f !== z || g !== T || De || l !== null && l.dependencies !== null && xf(l.dependencies) ? (typeof c == "function" && (Jc(
        t,
        u,
        c,
        e
      ), T = t.memoizedState), (A = De || sr(
        t,
        u,
        A,
        e,
        g,
        T,
        v
      ) || l !== null && l.dependencies !== null && xf(l.dependencies)) ? (S || typeof n.UNSAFE_componentWillUpdate != "function" && typeof n.componentWillUpdate != "function" || (typeof n.componentWillUpdate == "function" && n.componentWillUpdate(e, T, v), typeof n.UNSAFE_componentWillUpdate == "function" && n.UNSAFE_componentWillUpdate(
        e,
        T,
        v
      )), typeof n.componentDidUpdate == "function" && (t.flags |= 4), typeof n.getSnapshotBeforeUpdate == "function" && (t.flags |= 1024)) : (typeof n.componentDidUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 4), typeof n.getSnapshotBeforeUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 1024), t.memoizedProps = e, t.memoizedState = T), n.props = e, n.state = T, n.context = v, e = A) : (typeof n.componentDidUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 4), typeof n.getSnapshotBeforeUpdate != "function" || f === l.memoizedProps && g === l.memoizedState || (t.flags |= 1024), e = !1);
    }
    return n = e, Ka(l, t), e = (t.flags & 128) !== 0, n || e ? (n = t.stateNode, u = e && typeof u.getDerivedStateFromError != "function" ? null : n.render(), t.flags |= 1, l !== null && e ? (t.child = va(
      t,
      l.child,
      null,
      a
    ), t.child = va(
      t,
      null,
      u,
      a
    )) : ht(l, t, u, a), t.memoizedState = n.state, l = t.child) : l = oe(
      l,
      t,
      a
    ), l;
  }
  function Mr(l, t, u, e) {
    return aa(), t.flags |= 256, ht(l, t, u, e), t.child;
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
  function Pc(l, t, u) {
    return l = l !== null ? l.childLanes & ~u : 0, t && (l |= eu), l;
  }
  function Dr(l, t, u) {
    var e = t.pendingProps, a = !1, n = (t.flags & 128) !== 0, f;
    if ((f = n) || (f = l !== null && l.memoizedState === null ? !1 : (Ot.current & 2) !== 0), f && (a = !0, t.flags &= -129), f = (t.flags & 32) !== 0, t.flags &= -33, l === null) {
      if (al) {
        if (a ? Ue(t) : He(), (l = pl) ? (l = Wv(
          l,
          du
        ), l = l !== null && l.data !== "&" ? l : null, l !== null && (t.memoizedState = {
          dehydrated: l,
          treeContext: be !== null ? { id: xu, overflow: qu } : null,
          retryLane: 536870912,
          hydrationErrors: null
        }, u = fs(l), u.return = t, t.child = u, St = t, pl = null)) : l = null, l === null) throw ze(t);
        return k0(l) ? t.lanes = 32 : t.lanes = 536870912, null;
      }
      return n = e.children, e = e.fallback, a ? (He(), a = t.mode, n = ui(
        { mode: "hidden", children: n },
        a
      ), e = ea(
        e,
        a,
        u,
        null
      ), n.return = t, e.return = t, n.sibling = e, t.child = n, e = t.child, e.memoizedState = kc(u), e.childLanes = Pc(
        l,
        f,
        u
      ), t.memoizedState = Ic, Qn(null, e)) : (Ue(t), l0(t, n));
    }
    var c = l.memoizedState;
    if (c !== null) {
      var v = c.dehydrated;
      if (v !== null)
        return Wm(
          l,
          t,
          n,
          f,
          e,
          v,
          c,
          u
        );
    }
    return a ? (He(), a = e.fallback, n = t.mode, c = l.child, v = c.sibling, e = ee(c, {
      mode: "hidden",
      children: e.children
    }), e.subtreeFlags = c.subtreeFlags & 1206910976, v !== null ? a = ee(v, a) : (a = ea(
      a,
      n,
      u,
      null
    ), a.flags |= 2), a.return = t, e.return = t, e.sibling = a, t.child = e, Qn(null, e), e = t.child, a = l.child.memoizedState, a === null ? a = kc(u) : (n = a.cachePool, n !== null ? (c = ot._currentValue, n = n.parent !== c ? { parent: c, pool: c } : n) : n = ys(), a = {
      baseLanes: a.baseLanes | u,
      cachePool: n
    }), e.memoizedState = a, e.childLanes = Pc(
      l,
      f,
      u
    ), t.memoizedState = Ic, Qn(l.child, e)) : (Ue(t), u = l.child, l = u.sibling, u = ee(u, {
      mode: "visible",
      children: e.children
    }), u.return = t, u.sibling = null, l !== null && (f = t.deletions, f === null ? (t.deletions = [l], t.flags |= 16) : f.push(l)), t.child = u, t.memoizedState = null, u);
  }
  function l0(l, t) {
    return t = ui(
      { mode: "visible", children: t },
      l.mode
    ), t.return = l, l.child = t;
  }
  function ui(l, t) {
    return l = Zt(22, l, null, t), l.lanes = 0, l;
  }
  function ei(l, t, u) {
    return va(t, l.child, null, u), l = l0(
      t,
      t.pendingProps.children
    ), l.flags |= 2, t.memoizedState = null, l;
  }
  function Wm(l, t, u, e, a, n, f, c) {
    if (u)
      return t.flags & 256 ? (Ue(t), t.flags &= -257, ei(
        l,
        t,
        c
      )) : t.memoizedState !== null ? (He(), t.child = l.child, t.flags |= 128, null) : (He(), n = a.fallback, f = t.mode, a = ui(
        { mode: "visible", children: a.children },
        f
      ), n = ea(
        n,
        f,
        c,
        null
      ), n.flags |= 2, a.return = t, n.return = t, a.sibling = n, t.child = a, va(t, l.child, null, c), a = t.child, a.memoizedState = kc(c), a.childLanes = Pc(
        l,
        e,
        c
      ), t.memoizedState = Ic, Qn(null, a));
    if (Ue(t), k0(n)) {
      if (e = n.nextSibling && n.nextSibling.dataset, e) var v = e.dgst;
      return e = v, e !== "" && (a = Error(o(419)), a.stack = "", a.digest = e, Cn({ value: a, source: null, stack: null })), ei(
        l,
        t,
        c
      );
    }
    if (rt || fa(l, t, c, !1), e = (c & l.childLanes) !== 0, rt || e) {
      if (Ce.current !== null)
        return ei(
          l,
          t,
          c
        );
      if (e = Ul, e !== null && (a = wl(
        e,
        c
      ), a !== 0 && a !== f.retryLane))
        throw f.retryLane = a, ua(l, a), wt(e, l, a), Wc;
      return I0(n) || Ai(), ei(
        l,
        t,
        c
      );
    }
    return I0(n) ? (t.flags |= 192, t.child = l.child, null) : (l = f.treeContext, pl = gu(n.nextSibling), St = t, al = !0, _e = null, du = !1, l !== null && os(t, l), t = l0(
      t,
      a.children
    ), t.flags |= 134221824, t);
  }
  function Rr(l, t, u) {
    l.lanes |= t;
    var e = l.alternate;
    e !== null && (e.lanes |= t), Yf(l.return, t, u);
  }
  function Nr(l) {
    for (var t = null; l !== null; ) {
      var u = l.alternate;
      u !== null && Zf(u) === null && (t = l), l = l.sibling;
    }
    return t;
  }
  function ai(l, t, u, e, a, n) {
    var f = l.memoizedState;
    f === null ? l.memoizedState = {
      isBackwards: t,
      rendering: null,
      renderingStartTime: 0,
      last: e,
      tail: u,
      tailMode: a,
      treeForkCount: n
    } : (f.isBackwards = t, f.rendering = null, f.renderingStartTime = 0, f.last = e, f.tail = u, f.tailMode = a, f.treeForkCount = n);
  }
  function t0(l) {
    var t = l.child;
    for (l.child = null; t !== null; ) {
      var u = t.sibling;
      t.sibling = l.child, l.child = t, t = u;
    }
  }
  function u0(l, t, u) {
    var e = t.pendingProps, a = e.revealOrder, n = e.tail;
    e = e.children;
    var f = Ot.current;
    if (t.flags & 128)
      return Xn(t, f), null;
    var c = (f & 2) !== 0;
    if (c ? (f = f & 1 | 2, t.flags |= 128) : f &= 1, Xn(t, f), a === "backwards" && l !== null ? (t0(l), ht(l, t, e, u), t0(l)) : ht(l, t, e, u), e = al ? Nn : 0, !c && l !== null && (l.flags & 128) !== 0)
      l: for (l = t.child; l !== null; ) {
        if (l.tag === 13)
          l.memoizedState !== null && Rr(l, u, t);
        else if (l.tag === 19)
          Rr(l, u, t);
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
        u = Nr(t.child), u === null ? (a = t.child, t.child = null) : (a = u.sibling, u.sibling = null, t0(t)), ai(
          t,
          !0,
          a,
          null,
          n,
          e
        );
        break;
      case "unstable_legacy-backwards":
        for (u = null, a = t.child, t.child = null; a !== null; ) {
          if (l = a.alternate, l !== null && Zf(l) === null) {
            t.child = a;
            break;
          }
          l = a.sibling, a.sibling = u, u = a, a = l;
        }
        ai(
          t,
          !0,
          u,
          null,
          n,
          e
        );
        break;
      case "together":
        ai(
          t,
          !1,
          null,
          null,
          void 0,
          e
        );
        break;
      case "independent":
        t.memoizedState = null;
        break;
      default:
        u = Nr(t.child), u === null ? (a = t.child, t.child = null) : (a = u.sibling, u.sibling = null), ai(
          t,
          !1,
          a,
          u,
          n,
          e
        );
    }
    return t.child;
  }
  function Cr(l, t, u) {
    var e = t.pendingProps;
    return Oe(t, t.type, e.value), ht(l, t, e.children, u), t.child;
  }
  function oe(l, t, u) {
    if (l !== null && (t.dependencies = l.dependencies), xe |= t.lanes, (u & t.childLanes) === 0)
      if (l !== null) {
        if (fa(
          l,
          t,
          u,
          !1
        ), (u & t.childLanes) === 0)
          return null;
      } else return null;
    if (l !== null && t.child !== l.child)
      throw Error(o(153));
    if (t.child !== null) {
      for (l = t.child, u = ee(l, l.pendingProps), t.child = u, u.return = t; l.sibling !== null; )
        l = l.sibling, u = u.sibling = ee(l, l.pendingProps), u.return = t;
      u.sibling = null;
    }
    return t.child;
  }
  function e0(l, t) {
    return (l.lanes & t) !== 0 ? !0 : (l = l.dependencies, !!(l !== null && xf(l)));
  }
  function $m(l, t, u) {
    switch (t.tag) {
      case 3:
        wu(t, t.stateNode.containerInfo), Oe(t, ot, l.memoizedState.cache), aa();
        break;
      case 27:
      case 5:
        Ta(t);
        break;
      case 4:
        wu(t, t.stateNode.containerInfo);
        break;
      case 10:
        Oe(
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
        var e = t.memoizedState;
        if (e !== null) {
          if (e.dehydrated !== null)
            return Ue(t), t.flags |= 128, null;
          e = fa(
            l,
            t,
            u,
            !1
          );
          var a = t.child.childLanes;
          return e || (u & a) !== 0 ? Dr(l, t, u) : (Ue(t), l = oe(
            l,
            t,
            u
          ), l !== null ? l.sibling : null);
        }
        Ue(t);
        break;
      case 19:
        if (t.flags & 128)
          return u0(
            l,
            t,
            u
          );
        if (a = (l.flags & 128) !== 0, e = (u & t.childLanes) !== 0, e || (fa(
          l,
          t,
          u,
          !1
        ), e = (u & t.childLanes) !== 0), a) {
          if (e)
            return u0(
              l,
              t,
              u
            );
          t.flags |= 128;
        }
        if (a = t.memoizedState, a !== null && (a.rendering = null, a.tail = null, a.lastEffect = null), Xn(t, Ot.current), e) break;
        return null;
      case 22:
        return t.lanes = 0, Ar(
          l,
          t,
          u,
          t.pendingProps
        );
      case 24:
        Oe(t, ot, l.memoizedState.cache);
    }
    return oe(l, t, u);
  }
  function Ur(l, t, u) {
    if (l !== null)
      if (l.memoizedProps !== t.pendingProps)
        rt = !0;
      else {
        if (!e0(l, u) && (t.flags & 128) === 0)
          return rt = !1, $m(
            l,
            t,
            u
          );
        rt = (l.flags & 131072) !== 0;
      }
    else
      rt = !1, al && (t.flags & 1048576) !== 0 && cs(t, Nn, t.index);
    switch (t.lanes = 0, t.tag) {
      case 16:
        l: {
          var e = t.pendingProps;
          if (l = sa(t.elementType), t.type = l, typeof l == "function")
            sc(l) ? (e = da(l, e), t.tag = 1, t = Or(
              null,
              t,
              l,
              e,
              u
            )) : (t.tag = 0, t = $c(
              null,
              t,
              l,
              e,
              u
            ));
          else {
            if (l != null) {
              var a = l.$$typeof;
              if (a === N) {
                t.tag = 11, t = Sr(
                  null,
                  t,
                  l,
                  e,
                  u
                );
                break l;
              } else if (a === yl) {
                t.tag = 14, t = Er(
                  null,
                  t,
                  l,
                  e,
                  u
                );
                break l;
              } else if (a === Kl) {
                t.tag = 10, t.type = l, t = Cr(
                  null,
                  t,
                  u
                );
                break l;
              }
            }
            throw t = ol(l) || l, Error(o(306, t, ""));
          }
        }
        return t;
      case 0:
        return $c(
          l,
          t,
          t.type,
          t.pendingProps,
          u
        );
      case 1:
        return e = t.type, a = da(
          e,
          t.pendingProps
        ), Or(
          l,
          t,
          e,
          a,
          u
        );
      case 3:
        l: {
          if (wu(
            t,
            t.stateNode.containerInfo
          ), l === null) throw Error(o(387));
          e = t.pendingProps;
          var n = t.memoizedState;
          a = n.element, _c(l, t), qn(t, e, null, u);
          var f = t.memoizedState;
          if (e = f.cache, Oe(t, ot, e), e !== n.cache && hc(
            t,
            [ot],
            u,
            !0
          ), xn(), e = f.element, n.isDehydrated)
            if (n = {
              element: e,
              isDehydrated: !1,
              cache: f.cache
            }, t.updateQueue.baseState = n, t.memoizedState = n, t.flags & 256) {
              t = Mr(
                l,
                t,
                e,
                u
              );
              break l;
            } else if (e !== a) {
              a = ru(
                Error(o(424)),
                t
              ), Cn(a), t = Mr(
                l,
                t,
                e,
                u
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
              for (pl = gu(l.firstChild), St = t, al = !0, _e = null, du = !0, u = As(
                t,
                null,
                e,
                u
              ), t.child = u; u; )
                u.flags = u.flags & -3 | 134221824, u = u.sibling;
            }
          else {
            if (aa(), e === a) {
              t = oe(
                l,
                t,
                u
              );
              break l;
            }
            ht(l, t, e, u);
          }
          t = t.child;
        }
        return t;
      case 26:
        return Ka(l, t), l === null ? (u = u1(
          t.type,
          null,
          t.pendingProps,
          null
        )) ? t.memoizedState = u : al || (t.stateNode = Yv(
          t.type,
          t.pendingProps,
          Eu.current,
          t
        )) : t.memoizedState = u1(
          t.type,
          l.memoizedProps,
          t.pendingProps,
          l.memoizedState
        ), null;
      case 27:
        return Ta(t), l === null && al && (e = t.stateNode = kv(
          t.type,
          t.pendingProps,
          Eu.current
        ), St = t, du = !0, a = pl, je(t.type) ? (P0 = a, pl = gu(e.firstChild)) : pl = a), ht(
          l,
          t,
          t.pendingProps.children,
          u
        ), Ka(l, t), l === null && (t.flags |= 4194304), t.child;
      case 5:
        return l === null && al && ((a = e = pl) && (e = Zd(
          e,
          t.type,
          t.pendingProps,
          du
        ), e !== null ? (t.stateNode = e, St = t, pl = gu(e.firstChild), du = !1, a = !0) : a = !1), a || ze(t)), Ta(t), a = t.type, n = t.pendingProps, f = l !== null ? l.memoizedProps : null, e = n.children, Z0(a, n) ? e = null : f !== null && Z0(a, f) && (t.flags |= 32), t.memoizedState !== null && (a = Uc(
          l,
          t,
          Gm,
          null,
          null,
          u
        ), sn._currentValue = a), Ka(l, t), ht(l, t, e, u), t.child;
      case 6:
        return l === null && al && ((l = u = pl) && (u = Kd(
          u,
          t.pendingProps,
          du
        ), u !== null ? (t.stateNode = u, St = t, pl = null, l = !0) : l = !1), l || ze(t)), null;
      case 13:
        return Dr(l, t, u);
      case 4:
        return wu(
          t,
          t.stateNode.containerInfo
        ), e = t.pendingProps, l === null ? t.child = va(
          t,
          null,
          e,
          u
        ) : ht(l, t, e, u), t.child;
      case 11:
        return Sr(
          l,
          t,
          t.type,
          t.pendingProps,
          u
        );
      case 7:
        return e = t.pendingProps, Ka(l, t), ht(l, t, e, u), t.child;
      case 8:
        return ht(
          l,
          t,
          t.pendingProps.children,
          u
        ), t.child;
      case 12:
        return ht(
          l,
          t,
          t.pendingProps.children,
          u
        ), t.child;
      case 10:
        return Cr(l, t, u);
      case 9:
        return a = t.type._context, e = t.pendingProps.children, ia(t), a = _t(a), e = e(a), t.flags |= 1, ht(l, t, e, u), t.child;
      case 14:
        return Er(
          l,
          t,
          t.type,
          t.pendingProps,
          u
        );
      case 15:
        return Tr(
          l,
          t,
          t.type,
          t.pendingProps,
          u
        );
      case 19:
        return u0(l, t, u);
      case 31:
        return wm(l, t, u);
      case 22:
        return Ar(
          l,
          t,
          u,
          t.pendingProps
        );
      case 24:
        return ia(t), e = _t(ot), l === null ? (a = Tc(), a === null && (a = Ul, n = Sc(), a.pooledCache = n, n.refCount++, n !== null && (a.pooledCacheLanes |= u), a = n), t.memoizedState = { parent: e, cache: a }, bc(t), Oe(t, ot, a)) : ((l.lanes & u) !== 0 && (_c(l, t), qn(t, null, null, u), xn()), a = l.memoizedState, n = t.memoizedState, a.parent !== e ? (a = { parent: e, cache: e }, t.memoizedState = a, t.lanes === 0 && (t.memoizedState = t.updateQueue.baseState = a), Oe(t, ot, e)) : (e = n.cache, Oe(t, ot, e), e !== a.cache && hc(
          t,
          [ot],
          u,
          !0
        ))), ht(
          l,
          t,
          t.pendingProps.children,
          u
        ), t.child;
      case 30:
        return t.stateNode === null && (t.stateNode = {
          autoName: null,
          paired: null,
          clones: null,
          ref: null
        }), e = t.pendingProps, e.name != null && e.name !== "auto" ? t.flags |= l === null ? 18882560 : 18874368 : al && Bf(t), l !== null && l.memoizedProps.name !== e.name ? t.flags |= 4194816 : Ka(l, t), ht(l, t, e.children, u), t.child;
      case 29:
        throw t.pendingProps;
    }
    throw Error(o(156, t.tag));
  }
  function se(l) {
    l.flags |= 4;
  }
  function a0(l, t, u, e, a) {
    var n;
    if ((n = (l.mode & 32) !== 0) && (n = u === null ? f1(t, e) : f1(t, e) && (e.src !== u.src || e.srcSet !== u.srcSet)), n) {
      if (l.flags |= 16777216, (a & 335544128) === a)
        if (l.stateNode.complete) l.flags |= 8192;
        else if (vv()) l.flags |= 8192;
        else
          throw ra = jf, Ac;
    } else l.flags &= -16777217;
  }
  function Hr(l, t) {
    if (t.type !== "stylesheet" || (t.state.loading & 4) !== 0)
      l.flags &= -16777217;
    else if (l.flags |= 16777216, !i1(t))
      if (vv()) l.flags |= 8192;
      else
        throw ra = jf, Ac;
  }
  function ni(l, t) {
    t !== null && (l.flags |= 4), l.flags & 16384 && (t = l.tag !== 22 ? nt() : 536870912, l.lanes |= t, $a |= t);
  }
  function Vn(l, t) {
    if (!al)
      switch (l.tailMode) {
        case "visible":
          break;
        case "collapsed":
          for (var u = l.tail, e = null; u !== null; )
            u.alternate !== null && (e = u), u = u.sibling;
          e === null ? t || l.tail === null ? l.tail = null : l.tail.sibling = null : e.sibling = null;
          break;
        default:
          for (t = l.tail, u = null; t !== null; )
            t.alternate !== null && (u = t), t = t.sibling;
          u === null ? l.tail = null : u.sibling = null;
      }
  }
  function Yl(l) {
    var t = l.alternate !== null && l.alternate.child === l.child, u = 0, e = 0;
    if (t)
      for (var a = l.child; a !== null; )
        u |= a.lanes | a.childLanes, e |= a.subtreeFlags & 1206910976, e |= a.flags & 1206910976, a.return = l, a = a.sibling;
    else
      for (a = l.child; a !== null; )
        u |= a.lanes | a.childLanes, e |= a.subtreeFlags, e |= a.flags, a.return = l, a = a.sibling;
    return l.subtreeFlags |= e, l.childLanes = u, t;
  }
  function Im(l, t, u) {
    var e = t.pendingProps;
    switch (mc(t), t.tag) {
      case 16:
      case 15:
      case 0:
      case 11:
      case 7:
      case 8:
      case 12:
      case 9:
      case 14:
        return Yl(t), null;
      case 1:
        return Yl(t), null;
      case 3:
        return u = t.stateNode, e = null, l !== null && (e = l.memoizedState.cache), t.memoizedState.cache !== e && (t.flags |= 2048), fe(ot), Wu(), u.pendingContext && (u.context = u.pendingContext, u.pendingContext = null), (l === null || l.child === null) && (Xa(t) ? se(t) : l === null || l.memoizedState.isDehydrated && (t.flags & 256) === 0 || (t.flags |= 1024, yc())), Yl(t), null;
      case 26:
        var a = t.type, n = t.memoizedState;
        return l === null ? (se(t), n !== null ? (Yl(t), Hr(t, n)) : (Yl(t), a0(
          t,
          a,
          null,
          e,
          u
        ))) : n ? n !== l.memoizedState ? (se(t), Yl(t), Hr(t, n)) : (Yl(t), t.flags &= -16777217) : (l = l.memoizedProps, l !== e && se(t), Yl(t), a0(
          t,
          a,
          l,
          e,
          u
        )), null;
      case 27:
        if (de(t), u = Eu.current, a = t.type, l !== null && t.stateNode != null)
          l.memoizedProps !== e && se(t);
        else {
          if (!e) {
            if (t.stateNode === null)
              throw Error(o(166));
            return Yl(t), t.subtreeFlags &= -33554433, null;
          }
          l = Bl.current, Xa(t) ? ss(t) : (l = kv(a, e, u), t.stateNode = l, se(t));
        }
        return Yl(t), t.subtreeFlags &= -33554433, null;
      case 5:
        if (de(t), a = t.type, l !== null && t.stateNode != null)
          l.memoizedProps !== e && se(t);
        else {
          if (!e) {
            if (t.stateNode === null)
              throw Error(o(166));
            return Yl(t), t.subtreeFlags &= -33554433, null;
          }
          if (n = Bl.current, Xa(t))
            ss(t);
          else {
            var f = lf(
              Eu.current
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
                    n = typeof e.is == "string" ? f.createElement("select", {
                      is: e.is
                    }) : f.createElement("select"), e.multiple ? n.multiple = !0 : e.size && (n.size = e.size);
                    break;
                  default:
                    n = typeof e.is == "string" ? f.createElement(a, { is: e.is }) : f.createElement(a);
                }
            }
            n[dl] = t, n[El] = e;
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
            l: switch (Dt(n, a, e), a) {
              case "button":
              case "input":
              case "select":
              case "textarea":
                e = !!e.autoFocus;
                break l;
              case "img":
                e = !0;
                break l;
              default:
                e = !1;
            }
            e && se(t);
          }
        }
        return Yl(t), t.subtreeFlags &= -33554433, a0(
          t,
          t.type,
          l === null ? null : l.memoizedProps,
          t.pendingProps,
          u
        ), null;
      case 6:
        if (l && t.stateNode != null)
          l.memoizedProps !== e && se(t);
        else {
          if (typeof e != "string" && t.stateNode === null)
            throw Error(o(166));
          if (l = Eu.current, Xa(t)) {
            if (l = t.stateNode, u = t.memoizedProps, e = null, a = St, a !== null)
              switch (a.tag) {
                case 27:
                case 5:
                  e = a.memoizedProps;
              }
            l[dl] = t, l = !!(l.nodeValue === u || e !== null && e.suppressHydrationWarning === !0 || Uv(l.nodeValue, u)), l || ze(t, !0);
          } else
            l = lf(l).createTextNode(
              e
            ), l[dl] = t, t.stateNode = l;
        }
        return Yl(t), null;
      case 31:
        if (u = t.memoizedState, l === null || l.memoizedState !== null) {
          if (e = Xa(t), u !== null) {
            if (l === null) {
              if (!e) throw Error(o(318));
              if (l = t.memoizedState, l = l !== null ? l.dehydrated : null, !l) throw Error(o(557));
              l[dl] = t;
            } else
              aa(), (t.flags & 128) === 0 && (t.memoizedState = null), t.flags |= 4;
            Yl(t), l = !1;
          } else
            u = yc(), l !== null && l.memoizedState !== null && (l.memoizedState.hydrationErrors = u), l = !0;
          if (!l)
            return t.flags & 256 ? (lu(t), t) : (lu(t), null);
          if ((t.flags & 128) !== 0)
            throw Error(o(558));
        }
        return Yl(t), null;
      case 13:
        if (e = t.memoizedState, l === null || l.memoizedState !== null && l.memoizedState.dehydrated !== null) {
          if (a = Xa(t), e !== null && e.dehydrated !== null) {
            if (l === null) {
              if (!a) throw Error(o(318));
              if (a = t.memoizedState, a = a !== null ? a.dehydrated : null, !a) throw Error(o(317));
              a[dl] = t;
            } else
              aa(), (t.flags & 128) === 0 && (t.memoizedState = null), t.flags |= 4;
            Yl(t), a = !1;
          } else
            a = yc(), l !== null && l.memoizedState !== null && (l.memoizedState.hydrationErrors = a), a = !0;
          if (!a)
            return t.flags & 256 ? (lu(t), t) : (lu(t), null);
        }
        return lu(t), (t.flags & 128) !== 0 ? (t.lanes = u, t) : (u = e !== null, l = l !== null && l.memoizedState !== null, u && (e = t.child, a = null, e.alternate !== null && e.alternate.memoizedState !== null && e.alternate.memoizedState.cachePool !== null && (a = e.alternate.memoizedState.cachePool.pool), n = null, e.memoizedState !== null && e.memoizedState.cachePool !== null && (n = e.memoizedState.cachePool.pool), n !== a && (e.flags |= 2048)), u !== l && u && (t.child.flags |= 8192), ni(t, t.updateQueue), Yl(t), null);
      case 4:
        return Wu(), l === null && G0(t.stateNode.containerInfo), t.flags |= 67108864, Yl(t), null;
      case 10:
        return fe(t.type), Yl(t), null;
      case 19:
        if (Nc(t), e = t.memoizedState, e === null) return Yl(t), null;
        if (a = (t.flags & 128) !== 0, n = e.rendering, n === null)
          if (a) Vn(e, !1);
          else {
            if (Il !== 0 || l !== null && (l.flags & 128) !== 0)
              for (l = t.child; l !== null; ) {
                if (n = Zf(l), n !== null) {
                  for (t.flags |= 128, Vn(e, !1), l = n.updateQueue, t.updateQueue = l, ni(t, l), t.subtreeFlags = 0, l = u, u = t.child; u !== null; )
                    ns(u, l), u = u.sibling;
                  return Xn(
                    t,
                    Ot.current & 1 | 2
                  ), al && ae(t, e.treeForkCount), t.child;
                }
                l = l.sibling;
              }
            e.tail !== null && Ct() > hi && (t.flags |= 128, a = !0, Vn(e, !1), t.lanes = 4194304);
          }
        else {
          if (!a)
            if (l = Zf(n), l !== null) {
              if (t.flags |= 128, a = !0, l = l.updateQueue, t.updateQueue = l, ni(t, l), Vn(e, !0), e.tail === null && e.tailMode !== "collapsed" && e.tailMode !== "visible" && !n.alternate && !al)
                return Yl(t), null;
            } else
              2 * Ct() - e.renderingStartTime > hi && u !== 536870912 && (t.flags |= 128, a = !0, Vn(e, !1), t.lanes = 4194304);
          e.isBackwards ? (n.sibling = t.child, t.child = n) : (l = e.last, l !== null ? l.sibling = n : t.child = n, e.last = n);
        }
        if (e.tail !== null) {
          l = e.tail;
          l: {
            for (u = l; u !== null; ) {
              if (u.alternate !== null) {
                u = !1;
                break l;
              }
              u = u.sibling;
            }
            u = !0;
          }
          return e.rendering = l, e.tail = l.sibling, e.renderingStartTime = Ct(), l.sibling = null, n = Ot.current, n = a ? n & 1 | 2 : n & 1, e.tailMode === "visible" || e.tailMode === "collapsed" || !u || al ? Xn(t, n) : (u = n, ll(zt, t), ll(Ot, u), Ht === null && (Ht = t)), al && ae(t, e.treeForkCount), l;
        }
        return Yl(t), null;
      case 22:
      case 23:
        return lu(t), Dc(), e = t.memoizedState !== null, l !== null ? l.memoizedState !== null !== e && (t.flags |= 8192) : e && (t.flags |= 8192), e ? (u & 536870912) !== 0 && (t.flags & 128) === 0 && (Yl(t), t.subtreeFlags & 6 && (t.flags |= 8192)) : Yl(t), u = t.updateQueue, u !== null && ni(t, u.retryQueue), u = null, l !== null && l.memoizedState !== null && l.memoizedState.cachePool !== null && (u = l.memoizedState.cachePool.pool), e = null, t.memoizedState !== null && t.memoizedState.cachePool !== null && (e = t.memoizedState.cachePool.pool), e !== u && (t.flags |= 2048), l !== null && Ol(oa), null;
      case 24:
        return u = null, l !== null && (u = l.memoizedState.cache), t.memoizedState.cache !== u && (t.flags |= 2048), fe(ot), Yl(t), null;
      case 25:
        return null;
      case 30:
        return t.flags |= 33554432, Yl(t), null;
    }
    throw Error(o(156, t.tag));
  }
  function km(l, t) {
    switch (mc(t), t.tag) {
      case 1:
        return l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 3:
        return fe(ot), Wu(), l = t.flags, (l & 65536) !== 0 && (l & 128) === 0 ? (t.flags = l & -65537 | 128, t) : null;
      case 26:
      case 27:
      case 5:
        return de(t), null;
      case 31:
        if (t.memoizedState !== null) {
          if (lu(t), t.alternate === null)
            throw Error(o(340));
          aa();
        }
        return l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 13:
        if (lu(t), l = t.memoizedState, l !== null && l.dehydrated !== null) {
          if (t.alternate === null)
            throw Error(o(340));
          aa();
        }
        return l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 19:
        return Nc(t), l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, l = t.memoizedState, l !== null && (l.rendering = null, l.tail = null), t.flags |= 4, t) : null;
      case 4:
        return Wu(), null;
      case 10:
        return fe(t.type), null;
      case 22:
      case 23:
        return lu(t), Dc(), l !== null && Ol(oa), l = t.flags, l & 65536 ? (t.flags = l & -65537 | 128, t) : null;
      case 24:
        return fe(ot), null;
      case 25:
        return null;
      default:
        return null;
    }
  }
  function Br(l, t) {
    switch (mc(t), t.tag) {
      case 3:
        fe(ot), Wu();
        break;
      case 26:
      case 27:
      case 5:
        de(t);
        break;
      case 4:
        Wu();
        break;
      case 31:
        t.memoizedState !== null && lu(t);
        break;
      case 13:
        lu(t);
        break;
      case 19:
        Nc(t);
        break;
      case 10:
        fe(t.type);
        break;
      case 22:
      case 23:
        lu(t), Dc(), l !== null && Ol(oa);
        break;
      case 24:
        fe(ot);
    }
  }
  function Zn(l, t) {
    try {
      var u = t.updateQueue, e = u !== null ? u.lastEffect : null;
      if (e !== null) {
        var a = e.next;
        u = a;
        do {
          if ((u.tag & l) === l) {
            e = void 0;
            var n = u.create, f = u.inst;
            e = n(), f.destroy = e;
          }
          u = u.next;
        } while (u !== a);
      }
    } catch (c) {
      _l(t, t.return, c);
    }
  }
  function Be(l, t, u) {
    try {
      var e = t.updateQueue, a = e !== null ? e.lastEffect : null;
      if (a !== null) {
        var n = a.next;
        e = n;
        do {
          if ((e.tag & l) === l) {
            var f = e.inst, c = f.destroy;
            if (c !== void 0) {
              f.destroy = void 0, a = t;
              var v = u, S = c;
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
          e = e.next;
        } while (e !== n);
      }
    } catch (A) {
      _l(t, t.return, A);
    }
  }
  function pr(l) {
    var t = l.updateQueue;
    if (t !== null) {
      var u = l.stateNode;
      try {
        _s(t, u);
      } catch (e) {
        _l(l, l.return, e);
      }
    }
  }
  function Yr(l, t, u) {
    u.props = da(
      l.type,
      l.memoizedProps
    ), u.state = l.memoizedState;
    try {
      u.componentWillUnmount();
    } catch (e) {
      _l(l, t, e);
    }
  }
  function Xu(l, t) {
    try {
      var u = l.ref;
      if (u !== null) {
        switch (l.tag) {
          case 26:
          case 27:
          case 5:
            var e = l.stateNode;
            break;
          case 30:
            var a = l.stateNode, n = te(l.memoizedProps, a);
            (a.ref === null || a.ref.name !== n) && (a.ref = Qv(n)), e = a.ref;
            break;
          case 7:
            if (l.stateNode === null) {
              var f = new nu(l);
              b(
                l.child,
                !1,
                Qd,
                f,
                void 0,
                void 0
              ), l.stateNode = f;
            }
            e = l.stateNode;
            break;
          default:
            e = l.stateNode;
        }
        typeof u == "function" ? l.refCleanup = u(e) : u.current = e;
      }
    } catch (c) {
      _l(l, t, c);
    }
  }
  function Mt(l, t) {
    var u = l.ref, e = l.refCleanup;
    if (u !== null)
      if (typeof e == "function")
        try {
          e();
        } catch (a) {
          _l(l, t, a);
        } finally {
          l.refCleanup = null, l = l.alternate, l != null && (l.refCleanup = null);
        }
      else if (typeof u == "function")
        try {
          u(null);
        } catch (a) {
          _l(l, t, a);
        }
      else u.current = null;
  }
  function fi(l, t) {
    if ((l.tag === 5 || l.tag === 27 || l.tag === 6) && l.alternate === null && t !== null)
      for (var u = 0; u < t.length; u++)
        wv(
          l.stateNode,
          t[u]
        );
  }
  function xr(l) {
    for (var t = l.return; t !== null && (f0(t) && wv(l.stateNode, t.stateNode), !n0(t)); )
      t = t.return;
  }
  function Kn(l) {
    for (var t = l.return; t !== null && (f0(t) && Vd(l.stateNode, t.stateNode), !n0(t)); )
      t = t.return;
  }
  function n0(l) {
    return l.tag === 5 || l.tag === 3 || l.tag === 27;
  }
  function f0(l) {
    return l && l.tag === 7 && l.stateNode !== null;
  }
  function i0(l) {
    var t = l.type, u = l.memoizedProps, e = l.stateNode;
    try {
      l: switch (t) {
        case "button":
        case "input":
        case "select":
        case "textarea":
          u.autoFocus && e.focus();
          break l;
        case "img":
          u.src ? e.src = u.src : u.srcSet && (e.srcset = u.srcSet);
      }
    } catch (a) {
      _l(l, l.return, a);
    }
  }
  function c0(l, t, u) {
    try {
      var e = l.stateNode;
      zd(e, l.type, u, t), e[El] = t;
    } catch (a) {
      _l(l, l.return, a);
    }
  }
  function qr(l) {
    return l.tag === 5 || l.tag === 3 || l.tag === 26 || l.tag === 27 && je(l.type) || l.tag === 4;
  }
  function o0(l) {
    l: for (; ; ) {
      for (; l.sibling === null; ) {
        if (l.return === null || qr(l.return)) return null;
        l = l.return;
      }
      for (l.sibling.return = l.return, l = l.sibling; l.tag !== 5 && l.tag !== 6 && l.tag !== 18; ) {
        if (l.tag === 27 && je(l.type) || l.flags & 2 || l.child === null || l.tag === 4) continue l;
        l.child.return = l, l = l.child;
      }
      if (!(l.flags & 2)) return l.stateNode;
    }
  }
  function s0(l, t, u, e) {
    var a = l.tag;
    if (a === 5 || a === 6)
      a = l.stateNode, t ? (u.nodeType === 9 ? u.body : u.nodeName === "HTML" ? u.ownerDocument.body : u).insertBefore(a, t) : (t = u.nodeType === 9 ? u.body : u.nodeName === "HTML" ? u.ownerDocument.body : u, t.appendChild(a), u = u._reactRootContainer, u != null || t.onclick !== null || (t.onclick = Yu)), fi(l, e), sl = !0;
    else if (a !== 4 && (a === 27 && (fi(l, e), e = null, je(l.type) && (u = l.stateNode, t = null)), l = l.child, l !== null))
      for (s0(
        l,
        t,
        u,
        e
      ), l = l.sibling; l !== null; )
        s0(
          l,
          t,
          u,
          e
        ), l = l.sibling;
  }
  function ii(l, t, u, e) {
    var a = l.tag;
    if (a === 5 || a === 6)
      a = l.stateNode, t ? u.insertBefore(a, t) : u.appendChild(a), fi(l, e), sl = !0;
    else if (a !== 4 && (a === 27 && (fi(l, e), e = null, je(l.type) && (u = l.stateNode)), l = l.child, l !== null))
      for (ii(
        l,
        t,
        u,
        e
      ), l = l.sibling; l !== null; )
        ii(
          l,
          t,
          u,
          e
        ), l = l.sibling;
  }
  function Xr(l) {
    var t = l.stateNode, u = l.memoizedProps;
    try {
      for (var e = l.type, a = t.attributes; a.length; )
        t.removeAttributeNode(a[0]);
      Dt(t, e, u), t[dl] = l, t[El] = u;
    } catch (n) {
      _l(l, l.return, n);
    }
  }
  var ci = !1, tu = null;
  function Gr(l) {
    (l.tag === 30 || (l.subtreeFlags & 33554432) !== 0) && (ci = !0);
  }
  var Gu = null;
  function jr() {
    var l = Gu;
    return Gu = null, l;
  }
  var Kt = 0;
  function Ja(l, t, u, e, a) {
    return Kt = 0, Lr(
      l.child,
      t,
      u,
      e,
      a
    );
  }
  function Lr(l, t, u, e, a) {
    for (var n = !1; l !== null; ) {
      if (l.tag === 5) {
        var f = l.stateNode;
        if (e !== null) {
          var c = F0(f);
          e.push(c), c.view && (n = !0);
        } else
          n || F0(f).view && (n = !0);
        ci = !0, jv(
          f,
          Kt === 0 ? t : t + "_" + Kt,
          u
        ), Kt++;
      } else (l.tag !== 22 || l.memoizedState === null) && (l.tag === 30 && a || Lr(
        l.child,
        t,
        u,
        e,
        a
      ) && (n = !0));
      l = l.sibling;
    }
    return n;
  }
  function ju(l, t) {
    for (; l !== null; )
      l.tag === 5 ? Lv(l.stateNode, l.memoizedProps) : (l.tag !== 22 || l.memoizedState === null) && (l.tag === 30 && t || ju(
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
            throw Error(o(544));
          var u = t.name;
          t = ue(t.default, t.share), t !== "none" && (Ja(
            l,
            u,
            t,
            null,
            !1
          ) || ju(l.child, !1));
        }
        l = l.sibling;
      }
  }
  function r0(l, t) {
    if (l.tag === 30) {
      var u = l.stateNode, e = l.memoizedProps, a = te(e, u), n = ue(
        e.default,
        u.paired ? e.share : e.enter
      );
      n !== "none" ? Ja(l, a, n, null, !1) ? (oi(l), u.paired || t || ln(l, e.onEnter)) : ju(l.child, !1) : oi(l);
    } else if ((l.subtreeFlags & 33554432) !== 0)
      for (l = l.child; l !== null; )
        r0(l, t), l = l.sibling;
    else oi(l);
  }
  function v0(l) {
    if (tu !== null && tu.size !== 0) {
      var t = tu;
      if ((l.subtreeFlags & 18874368) !== 0)
        for (l = l.child; l !== null; ) {
          if (l.tag !== 22 || l.memoizedState === null) {
            if (l.tag === 30 && (l.flags & 18874368) !== 0) {
              var u = l.memoizedProps, e = u.name;
              if (e != null && e !== "auto") {
                var a = t.get(e);
                if (a !== void 0) {
                  var n = ue(
                    u.default,
                    u.share
                  );
                  if (n !== "none" && (Ja(
                    l,
                    e,
                    n,
                    null,
                    !1
                  ) ? (n = l.stateNode, a.paired = n, n.paired = a, ln(l, u.onShare)) : ju(l.child, !1)), t.delete(e), t.size === 0) break;
                }
              }
            }
            v0(l);
          }
          l = l.sibling;
        }
    }
  }
  function m0(l) {
    if (l.tag === 30) {
      var t = l.memoizedProps, u = te(t, l.stateNode), e = tu !== null ? tu.get(u) : void 0, a = ue(
        t.default,
        e !== void 0 ? t.share : t.exit
      );
      a !== "none" && (Ja(l, u, a, null, !1) ? e !== void 0 ? (a = l.stateNode, e.paired = a, a.paired = e, tu.delete(u), ln(l, t.onShare)) : ln(l, t.onExit) : ju(l.child, !1)), tu !== null && v0(l);
    } else if ((l.subtreeFlags & 33554432) !== 0)
      for (l = l.child; l !== null; )
        m0(l), l = l.sibling;
    else
      tu !== null && v0(l);
  }
  function Qr(l) {
    for (l = l.child; l !== null; ) {
      if (l.tag === 30) {
        var t = l.memoizedProps, u = te(t, l.stateNode);
        t = ue(t.default, t.update), l.flags &= -5, t !== "none" && Ja(
          l,
          u,
          t,
          l.memoizedState = [],
          !1
        );
      } else
        (l.subtreeFlags & 33554432) !== 0 && Qr(l);
      l = l.sibling;
    }
  }
  function d0(l) {
    if ((l.subtreeFlags & 18874368) !== 0)
      for (l = l.child; l !== null; ) {
        if (l.tag !== 22 || l.memoizedState === null) {
          if (l.tag === 30 && (l.flags & 18874368) !== 0) {
            var t = l.stateNode;
            t.paired !== null && (t.paired = null, ju(l.child, !1));
          }
          d0(l);
        }
        l = l.sibling;
      }
  }
  function si(l) {
    if (l.tag === 30)
      l.stateNode.paired = null, ju(l.child, !1), d0(l);
    else if ((l.subtreeFlags & 33554432) !== 0)
      for (l = l.child; l !== null; )
        si(l), l = l.sibling;
    else d0(l);
  }
  function Vr(l) {
    for (l = l.child; l !== null; )
      l.tag === 30 ? ju(l.child, !1) : (l.subtreeFlags & 33554432) !== 0 && Vr(l), l = l.sibling;
  }
  function y0(l, t, u, e, a, n, f) {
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
          Kt === 0 ? u : u + "_" + Kt,
          a
        ), c && (l.flags & 4) !== 0 || (Gu === null && (Gu = []), Gu.push(
          v,
          Kt === 0 ? e : e + "_" + Kt,
          t.memoizedProps
        )), Kt++;
      } else (t.tag !== 22 || t.memoizedState === null) && (t.tag === 30 && f ? l.flags |= t.flags & 32 : y0(
        l,
        t.child,
        u,
        e,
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
        var u = l.memoizedProps, e = l.stateNode, a = te(u, e), n = ue(u.default, u.update), f;
        f = l.memoizedState, l.memoizedState = null, e = l;
        var c = l.child;
        Kt = 0, a = y0(
          e,
          c,
          a,
          a,
          n,
          f,
          !1
        ), (l.flags & 4) !== 0 && a && ln(l, u.onUpdate);
      } else
        (l.subtreeFlags & 33554432) !== 0 && Zr(l);
      l = l.sibling;
    }
  }
  var Et = !1, Al = !1, Lu = !1, g0 = !1, Kr = typeof WeakSet == "function" ? WeakSet : Set, Tt = null, Qu = !1, Jn = !1, ri = !1, h0 = !1;
  function Pm(l, t, u) {
    if (l = l.containerInfo, Q0 = rn, l = Wo(l), ec(l)) {
      if ("selectionStart" in l)
        var e = {
          start: l.selectionStart,
          end: l.selectionEnd
        };
      else
        l: {
          e = (e = l.ownerDocument) && e.defaultView || window;
          var a = e.getSelection && e.getSelection();
          if (a && a.rangeCount !== 0) {
            e = a.anchorNode;
            var n = a.anchorOffset, f = a.focusNode;
            a = a.focusOffset;
            try {
              e.nodeType, f.nodeType;
            } catch {
              e = null;
              break l;
            }
            var c = 0, v = -1, S = -1, A = 0, z = 0, g = l, T = null;
            t: for (; ; ) {
              for (var R; g !== e || n !== 0 && g.nodeType !== 3 || (v = c + n), g !== f || a !== 0 && g.nodeType !== 3 || (S = c + a), g.nodeType === 3 && (c += g.nodeValue.length), (R = g.firstChild) !== null; )
                T = g, g = R;
              for (; ; ) {
                if (g === l) break t;
                if (T === e && ++A === n && (v = c), T === f && ++z === a && (S = c), (R = g.nextSibling) !== null) break;
                g = T, T = g.parentNode;
              }
              g = R;
            }
            e = v === -1 || S === -1 ? null : { start: v, end: S };
          } else e = null;
        }
      e = e || { start: 0, end: 0 };
    } else e = null;
    for (V0 = { focusedElem: l, selectionRange: e }, rn = !1, u = (u & 335544064) === u, Tt = t, t = u ? 9270 : 1024; Tt !== null; ) {
      if (l = Tt, u && (e = l.deletions, e !== null))
        for (n = 0; n < e.length; n++)
          u && m0(e[n]);
      if (l.alternate === null && (l.flags & 2) !== 0)
        u && Gr(l), vi(u);
      else {
        if (l.tag === 22) {
          if (e = l.alternate, l.memoizedState !== null) {
            e !== null && e.memoizedState === null && u && m0(e), vi(u);
            continue;
          } else if (e !== null && e.memoizedState !== null) {
            u && Gr(l), vi(u);
            continue;
          }
        }
        e = l.child, (l.subtreeFlags & t) !== 0 && e !== null ? (e.return = l, Tt = e) : (u && Qr(l), vi(u));
      }
    }
    tu = null;
  }
  function vi(l) {
    for (; Tt !== null; ) {
      var t = Tt, u = l, e = t.alternate, a = t.flags;
      switch (t.tag) {
        case 0:
        case 11:
        case 15:
          break;
        case 1:
          if ((a & 1024) !== 0 && e !== null) {
            u = void 0, a = e.memoizedProps, e = e.memoizedState;
            var n = t.stateNode;
            try {
              var f = da(
                t.type,
                a
              );
              u = n.getSnapshotBeforeUpdate(
                f,
                e
              ), n.__reactInternalSnapshotBeforeUpdate = u;
            } catch (c) {
              _l(t, t.return, c);
            }
          }
          break;
        case 3:
          if ((a & 1024) !== 0) {
            if (e = t.stateNode.containerInfo, u = e.nodeType, u === 9)
              $0(e);
            else if (u === 1)
              switch (e.nodeName) {
                case "HEAD":
                case "HTML":
                case "BODY":
                  $0(e);
                  break;
                default:
                  e.textContent = "";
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
          u && e !== null && (u = te(
            e.memoizedProps,
            e.stateNode
          ), a = t.memoizedProps, a = ue(a.default, a.update), a !== "none" && Ja(
            e,
            u,
            a,
            e.memoizedState = [],
            !0
          ));
          break;
        default:
          if ((a & 1024) !== 0) throw Error(o(163));
      }
      if (e = t.sibling, e !== null) {
        e.return = t.return, Tt = e;
        break;
      }
      Tt = t.return;
    }
  }
  function Jr(l, t, u) {
    var e = u.flags;
    switch (u.tag) {
      case 0:
      case 11:
      case 15:
        Vu(l, u), e & 4 && Zn(5, u);
        break;
      case 1:
        if (Vu(l, u), e & 4)
          if (l = u.stateNode, t === null)
            try {
              l.componentDidMount();
            } catch (f) {
              _l(u, u.return, f);
            }
          else {
            var a = da(
              u.type,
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
                u,
                u.return,
                f
              );
            }
          }
        e & 64 && pr(u), e & 512 && Xu(u, u.return);
        break;
      case 3:
        if (Vu(l, u), e & 64 && (l = u.updateQueue, l !== null)) {
          if (t = null, u.child !== null)
            switch (u.child.tag) {
              case 27:
              case 5:
                t = u.child.stateNode;
                break;
              case 1:
                t = u.child.stateNode;
            }
          try {
            _s(l, t);
          } catch (f) {
            _l(u, u.return, f);
          }
        }
        break;
      case 27:
        t === null && e & 4 && Xr(u);
      case 26:
      case 5:
        Vu(l, u), t === null && e & 4 && i0(u), e & 512 && Xu(u, u.return);
        break;
      case 12:
        Vu(l, u);
        break;
      case 31:
        Vu(l, u), e & 4 && $r(l, u);
        break;
      case 13:
        Vu(l, u), e & 4 && Ir(l, u), e & 64 && (l = u.memoizedState, l !== null && (l = l.dehydrated, l !== null && (u = rd.bind(
          null,
          u
        ), Jd(l, u))));
        break;
      case 22:
        if (e = u.memoizedState !== null || Et, !e) {
          var n = t !== null && t.memoizedState !== null || Al;
          t = Et, a = Al, Et = e, (Al = n) && !a ? (e = 2, (u.subtreeFlags & 8772) !== 0 && (e |= 1), Mu(
            l,
            u,
            e
          )) : Vu(l, u), Et = t, Al = a;
        }
        break;
      case 30:
        Vu(l, u), e & 512 && Xu(u, u.return);
        break;
      case 7:
        e & 512 && Xu(u, u.return);
      default:
        Vu(l, u);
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
          var u = l.stateNode;
          if (t) {
            var e = u.style;
            typeof e.setProperty == "function" ? e.setProperty("display", "none", "important") : e.display = "none";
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
          t ? Gv(c, !0) : Gv(l.stateNode, !1);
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
          var u = l, e = t;
          switch (u.tag) {
            case 4:
              Fr(u, e);
              break l;
            case 22:
              u.memoizedState === null && E0(u, e);
              break l;
            default:
              E0(u, e);
          }
        }
        l = l.sibling;
      }
  }
  function wr(l) {
    var t = l.alternate;
    t !== null && (l.alternate = null, wr(t)), l.child = null, l.deletions = null, l.sibling = null, l.tag === 5 && (t = l.stateNode, t !== null && bu(t)), l.stateNode = null, l.return = null, l.dependencies = null, l.memoizedProps = null, l.memoizedState = null, l.pendingProps = null, l.stateNode = null, l.updateQueue = null;
  }
  var Gl = null, Jt = !1;
  function zu(l, t, u) {
    for (u = u.child; u !== null; )
      Wr(l, t, u), u = u.sibling;
  }
  function Wr(l, t, u) {
    if (G && typeof G.onCommitFiberUnmount == "function")
      try {
        G.onCommitFiberUnmount(Y, u);
      } catch {
      }
    switch (u.tag) {
      case 26:
        Al || Mt(u, t), zu(
          l,
          t,
          u
        ), u.memoizedState ? u.memoizedState.count-- : u.stateNode && !Al && (u = u.stateNode, u.parentNode.removeChild(u));
        break;
      case 27:
        Al || Mt(u, t), Kn(u);
        var e = Gl, a = Jt;
        je(u.type) && (Gl = u.stateNode, Jt = !1), zu(
          l,
          t,
          u
        ), Pv(
          u.stateNode,
          u.type,
          u.memoizedProps
        ), Gl = e, Jt = a;
        break;
      case 5:
        Al || Mt(u, t), Kn(u);
      case 6:
        if (u.tag === 6 && Kn(u), e = Gl, a = Jt, Gl = null, zu(
          l,
          t,
          u
        ), Gl = e, Jt = a, Gl !== null)
          if (Jt)
            try {
              (Gl.nodeType === 9 ? Gl.body : Gl.nodeName === "HTML" ? Gl.ownerDocument.body : Gl).removeChild(u.stateNode), sl = !0;
            } catch (n) {
              _l(
                u,
                t,
                n
              );
            }
          else
            try {
              Gl.removeChild(u.stateNode), sl = !0;
            } catch (n) {
              _l(
                u,
                t,
                n
              );
            }
        break;
      case 18:
        Gl !== null && (Jt ? (l = Gl, Xv(
          l.nodeType === 9 ? l.body : l.nodeName === "HTML" ? l.ownerDocument.body : l,
          u.stateNode
        ), vn(l)) : Xv(Gl, u.stateNode));
        break;
      case 4:
        e = Gl, a = Jt, Gl = u.stateNode.containerInfo, Jt = !0, zu(
          l,
          t,
          u
        ), Gl = e, Jt = a;
        break;
      case 0:
      case 11:
      case 14:
      case 15:
        Be(2, u, t), Al || Be(4, u, t), zu(
          l,
          t,
          u
        );
        break;
      case 1:
        Al || (Mt(u, t), e = u.stateNode, typeof e.componentWillUnmount == "function" && Yr(
          u,
          t,
          e
        )), zu(
          l,
          t,
          u
        );
        break;
      case 21:
        zu(
          l,
          t,
          u
        );
        break;
      case 22:
        Al = (e = Al) || u.memoizedState !== null, zu(
          l,
          t,
          u
        ), Al = e;
        break;
      case 30:
        Mt(u, t), zu(
          l,
          t,
          u
        );
        break;
      case 7:
        Al || Mt(u, t), zu(
          l,
          t,
          u
        );
        break;
      default:
        zu(
          l,
          t,
          u
        );
    }
  }
  function $r(l, t) {
    if (t.memoizedState === null && (l = t.alternate, l !== null && (l = l.memoizedState, l !== null))) {
      l = l.dehydrated;
      try {
        vn(l);
      } catch (u) {
        _l(t, t.return, u);
      }
    }
  }
  function Ir(l, t) {
    if (t.memoizedState === null && (l = t.alternate, l !== null && (l = l.memoizedState, l !== null && (l = l.dehydrated, l !== null))))
      try {
        vn(l);
      } catch (u) {
        _l(t, t.return, u);
      }
  }
  function ld(l) {
    switch (l.tag) {
      case 31:
      case 13:
      case 19:
        var t = l.stateNode;
        return t === null && (t = l.stateNode = new Kr()), t;
      case 22:
        return l = l.stateNode, t = l._retryCache, t === null && (t = l._retryCache = new Kr()), t;
      default:
        throw Error(o(435, l.tag));
    }
  }
  function mi(l, t) {
    var u = ld(l);
    t.forEach(function(e) {
      if (!u.has(e)) {
        u.add(e);
        var a = vd.bind(null, l, e);
        e.then(a, a);
      }
    });
  }
  function Xt(l, t, u) {
    var e = t.deletions;
    if (e !== null)
      for (var a = 0; a < e.length; a++) {
        var n = e[a], f = l, c = t, v = c;
        l: for (; v !== null; ) {
          switch (v.tag) {
            case 27:
              if (je(v.type)) {
                Gl = v.stateNode, Jt = !1;
                break l;
              }
              break;
            case 5:
              Gl = v.stateNode, Jt = !1;
              break l;
            case 3:
            case 4:
              Gl = v.stateNode.containerInfo, Jt = !0;
              break l;
          }
          v = v.return;
        }
        if (Gl === null) throw Error(o(160));
        Wr(f, c, n), Gl = null, Jt = !1, f = n.alternate, f !== null && (f.return = null), n.return = null;
      }
    if (t.subtreeFlags & 13886)
      for (t = t.child; t !== null; )
        kr(t, l, u), t = t.sibling;
  }
  var Ou = null;
  function kr(l, t, u) {
    var e = l.alternate, a = l.flags;
    switch (l.tag) {
      case 0:
      case 11:
      case 14:
      case 15:
        if (a & 4 && (e = l.updateQueue, e = e !== null ? e.events : null, e !== null))
          for (var n = 0; n < e.length; n++) {
            var f = e[n];
            f.ref.impl = f.nextImpl;
          }
        Xt(t, l, u), Gt(l), a & 4 && (Be(3, l, l.return), Zn(3, l), Be(5, l, l.return));
        break;
      case 1:
        Xt(t, l, u), Gt(l), a & 512 && (Al || e === null || Mt(e, e.return)), a & 64 && Et && (l = l.updateQueue, l !== null && (t = l.callbacks, t !== null && (u = l.shared.hiddenCallbacks, l.shared.hiddenCallbacks = u === null ? t : u.concat(t))));
        break;
      case 26:
        if (n = Ou, Xt(t, l, u), Gt(l), a & 512 && (Al || e === null || Mt(e, e.return)), a & 4)
          if (a = e !== null ? e.memoizedState : null, u = l.memoizedState, e === null)
            if (u === null)
              if (l.stateNode === null)
                if (Et)
                  l.stateNode = Yv(
                    l.type,
                    l.memoizedProps,
                    t.containerInfo,
                    l
                  );
                else {
                  l: {
                    t = l.type, u = l.memoizedProps, a = n.ownerDocument || n;
                    t: switch (t) {
                      case "title":
                        e = a.getElementsByTagName("title")[0], (!e || e[pu] || e[dl] || e.namespaceURI === "http://www.w3.org/2000/svg" || e.hasAttribute("itemprop")) && (e = a.createElement(t), a.head.insertBefore(
                          e,
                          a.querySelector("head > title")
                        )), Dt(e, t, u), e[dl] = l, ct(e), t = e;
                        break l;
                      case "link":
                        if (n = n1(
                          "link",
                          "href",
                          a
                        ).get(t + (u.href || ""))) {
                          for (f = 0; f < n.length; f++)
                            if (e = n[f], e.getAttribute("href") === (u.href == null || u.href === "" ? null : u.href) && e.getAttribute("rel") === (u.rel == null ? null : u.rel) && e.getAttribute("title") === (u.title == null ? null : u.title) && e.getAttribute("crossorigin") === (u.crossOrigin == null ? null : u.crossOrigin)) {
                              n.splice(f, 1);
                              break t;
                            }
                        }
                        e = a.createElement(t), Dt(e, t, u), a.head.appendChild(e);
                        break;
                      case "meta":
                        if (n = n1(
                          "meta",
                          "content",
                          a
                        ).get(t + (u.content || ""))) {
                          for (f = 0; f < n.length; f++)
                            if (e = n[f], e.getAttribute("content") === (u.content == null ? null : "" + u.content) && e.getAttribute("name") === (u.name == null ? null : u.name) && e.getAttribute("property") === (u.property == null ? null : u.property) && e.getAttribute("http-equiv") === (u.httpEquiv == null ? null : u.httpEquiv) && e.getAttribute("charset") === (u.charSet == null ? null : u.charSet)) {
                              n.splice(f, 1);
                              break t;
                            }
                        }
                        e = a.createElement(t), Dt(e, t, u), a.head.appendChild(e);
                        break;
                      default:
                        throw Error(o(468, t));
                    }
                    e[dl] = l, ct(e), t = e;
                  }
                  l.stateNode = t;
                }
              else
                Et || eo(n, l.type, l.stateNode);
            else
              l.stateNode = a1(
                n,
                u,
                l.memoizedProps
              );
          else
            a !== u ? (a === null ? (t = e.stateNode, t === null || Al || t.parentNode.removeChild(t)) : a.count--, u === null ? Et || eo(n, l.type, l.stateNode) : a1(n, u, l.memoizedProps)) : u === null && l.stateNode !== null && c0(
              l,
              l.memoizedProps,
              e.memoizedProps
            );
        break;
      case 27:
        Xt(t, l, u), Gt(l), a & 512 && (Al || e === null || Mt(e, e.return)), e !== null && a & 4 && c0(
          l,
          l.memoizedProps,
          e.memoizedProps
        );
        break;
      case 5:
        if (n = Lu, Lu = !1, Xt(t, l, u), Lu = n, Gt(l), a & 512 && (Al || e === null || Mt(e, e.return)), l.flags & 32) {
          t = l.stateNode;
          try {
            Ra(t, ""), sl = !0;
          } catch (A) {
            _l(l, l.return, A);
          }
        }
        a & 4 && l.stateNode != null && (t = l.memoizedProps, c0(
          l,
          t,
          e !== null ? e.memoizedProps : t
        )), a & 1024 && (g0 = !0);
        break;
      case 6:
        if (Xt(t, l, u), Gt(l), a & 4) {
          if (l.stateNode === null)
            throw Error(o(162));
          t = l.memoizedProps, u = l.stateNode;
          try {
            u.nodeValue = t, sl = !0;
          } catch (A) {
            _l(l, l.return, A);
          }
        }
        break;
      case 3:
        if (sl = !1, Ri = null, n = Ou, Ou = tf(t.containerInfo), Xt(t, l, u), Ou = n, Gt(l), a & 4 && e !== null && e.memoizedState.isDehydrated)
          try {
            vn(t.containerInfo);
          } catch (A) {
            _l(l, l.return, A);
          }
        g0 && (g0 = !1, Pr(l)), sl = !1;
        break;
      case 4:
        a = Lu, Lu = Et, e = bt(), n = Ou, Ou = tf(
          l.stateNode.containerInfo
        ), Xt(t, l, u), Gt(l), Ou = n, sl && Jn && (ri = !0), sl = e, Lu = a;
        break;
      case 12:
        Xt(t, l, u), Gt(l);
        break;
      case 31:
        Xt(t, l, u), Gt(l), a & 4 && (t = l.updateQueue, t !== null && (l.updateQueue = null, mi(l, t)));
        break;
      case 13:
        Xt(t, l, u), Gt(l), l.child.flags & 8192 && l.memoizedState !== null != (e !== null && e.memoizedState !== null) && (gi = Ct()), a & 4 && (t = l.updateQueue, t !== null && (l.updateQueue = null, mi(l, t)));
        break;
      case 22:
        n = l.memoizedState !== null, f = e !== null && e.memoizedState !== null;
        var c = Et, v = Al, S = Lu;
        Et = c || n, Lu = S || n, Al = v || f, Xt(t, l, u), Al = v, Lu = S, Et = c, Gt(l), a & 8192 && (t = l.stateNode, t._visibility = n ? t._visibility & -2 : t._visibility | 1, !n || e === null || f || Et || Al || (t = f || Al, u = Et, e = Al, Et = n || Et, Al = t, pe(l, 2), Et = u, Al = e), !n && Lu || S0(l, n)), a & 4 && (t = l.updateQueue, t !== null && (u = t.retryQueue, u !== null && (t.retryQueue = null, mi(l, u))));
        break;
      case 19:
        Xt(t, l, u), Gt(l), a & 4 && (t = l.updateQueue, t !== null && (l.updateQueue = null, mi(l, t)));
        break;
      case 30:
        a & 512 && (Al || e === null || Mt(e, e.return)), a = bt(), n = Jn, f = (u & 335544064) === u, c = l.memoizedProps, Jn = f && ue(
          c.default,
          c.update
        ) !== "none", Xt(t, l, u), Gt(l), f && e !== null && sl && (l.flags |= 4), Jn = n, sl = a;
        break;
      case 21:
        break;
      case 7:
        a & 512 && (Al || e === null || Mt(e, e.return)), e && e.stateNode !== null && (e.stateNode._fragmentFiber = l);
      default:
        Xt(t, l, u), Gt(l);
    }
  }
  function Gt(l) {
    var t = l.flags;
    if (t & 2) {
      try {
        for (var u, e = l.return; e !== null; ) {
          if (qr(e)) {
            u = e;
            break;
          }
          e = e.return;
        }
        e = null;
        for (var a = l.return; a !== null; ) {
          if (f0(a)) {
            var n = a.stateNode;
            e === null ? e = [n] : e.push(n);
          }
          if (n0(a)) break;
          a = a.return;
        }
        var f = e;
        if (u == null) throw Error(o(160));
        switch (u.tag) {
          case 27:
            var c = u.stateNode, v = o0(l);
            ii(
              l,
              v,
              c,
              f
            );
            break;
          case 5:
            var S = u.stateNode;
            u.flags & 32 && (Ra(S, ""), u.flags &= -33);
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
            var z = u.stateNode.containerInfo, g = o0(l);
            s0(
              l,
              g,
              z,
              f
            );
            break;
          default:
            throw Error(o(161));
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
        Pr(t), t.tag === 5 && t.flags & 1024 && (t = t.stateNode, rn = !0, t.reset(), rn = !1), l = l.sibling;
      }
  }
  function Fa(l, t) {
    if (t.subtreeFlags & 9270)
      for (t = t.child; t !== null; )
        lv(t, l), t = t.sibling;
    else Zr(t);
  }
  function lv(l, t) {
    var u = l.alternate;
    if (u === null) r0(l, !1);
    else
      switch (l.tag) {
        case 3:
          if (h0 = Qu = !1, jr(), Fa(t, l), !Qu && !ri) {
            if (l = Gu, l !== null)
              for (var e = 0; e < l.length; e += 3) {
                u = l[e];
                var a = l[e + 1];
                Lv(u, l[e + 2]), u = u.ownerDocument.documentElement, u !== null && u.animate(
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
          Gu = null;
          break;
        case 5:
          Fa(t, l);
          break;
        case 4:
          e = Qu, Qu = !1, Fa(t, l), Qu && (ri = !0), Qu = e;
          break;
        case 22:
          l.memoizedState === null && (u.memoizedState !== null ? r0(l, !1) : Fa(t, l));
          break;
        case 30:
          e = Qu, a = jr(), Qu = !1, Fa(t, l), Qu && (l.flags |= 4);
          var n = l.memoizedProps, f = l.stateNode;
          t = te(n, f), f = te(u.memoizedProps, f);
          var c = ue(n.default, n.update);
          c === "none" ? t = !1 : (n = u.memoizedState, u.memoizedState = null, u = l.child, Kt = 0, t = y0(
            l,
            u,
            t,
            f,
            c,
            n,
            !0
          ), Kt !== (n === null ? 0 : n.length) && (l.flags |= 32)), (l.flags & 4) !== 0 && t ? (ln(
            l,
            l.memoizedProps.onUpdate
          ), Gu = a) : a !== null && (a.push.apply(a, Gu), Gu = a), Qu = (l.flags & 32) !== 0 ? !0 : e;
          break;
        default:
          Fa(t, l);
      }
  }
  function Vu(l, t) {
    if (t.subtreeFlags & 8772)
      for (t = t.child; t !== null; )
        Jr(l, t.alternate, t), t = t.sibling;
  }
  function pe(l, t) {
    for (l = l.child; l !== null; ) {
      var u = l, e = t;
      switch (u.tag) {
        case 0:
        case 11:
        case 14:
        case 15:
          Be(4, u, u.return), pe(
            u,
            e
          );
          break;
        case 1:
          Mt(u, u.return);
          var a = u.stateNode;
          typeof a.componentWillUnmount == "function" && Yr(
            u,
            u.return,
            a
          ), pe(
            u,
            e
          );
          break;
        case 27:
          (e & 2) !== 0 && Pv(
            u.stateNode,
            u.type,
            u.memoizedProps
          );
        case 5:
          Mt(u, u.return), u.tag !== 5 && u.tag !== 27 || Kn(u), pe(
            u,
            e
          );
          break;
        case 6:
          Kn(u);
          break;
        case 26:
          Mt(u, u.return), a = u.stateNode, u.memoizedState !== null || a === null || Al || a.parentNode.removeChild(a), pe(
            u,
            e
          );
          break;
        case 22:
          u.memoizedState === null && pe(
            u,
            e
          );
          break;
        case 30:
          Mt(u, u.return), pe(
            u,
            e
          );
          break;
        case 7:
          Mt(u, u.return);
        default:
          pe(
            u,
            e
          );
      }
      l = l.sibling;
    }
  }
  function Mu(l, t, u) {
    for (u = (t.subtreeFlags & 8772) !== 0 ? u : u & -2, t = t.child; t !== null; ) {
      var e = t.alternate, a = l, n = t, f = n.flags, c = (u & 1) !== 0;
      switch (n.tag) {
        case 0:
        case 11:
        case 15:
          Mu(
            a,
            n,
            u
          ), Zn(4, n);
          break;
        case 1:
          if (Mu(
            a,
            n,
            u
          ), e = n, a = e.stateNode, typeof a.componentDidMount == "function")
            try {
              a.componentDidMount();
            } catch (A) {
              _l(e, e.return, A);
            }
          if (e = n, a = e.updateQueue, a !== null) {
            var v = e.stateNode;
            try {
              var S = a.shared.hiddenCallbacks;
              if (S !== null)
                for (a.shared.hiddenCallbacks = null, a = 0; a < S.length; a++)
                  bs(S[a], v);
            } catch (A) {
              _l(e, e.return, A);
            }
          }
          c && f & 64 && pr(n), Xu(n, n.return);
          break;
        case 27:
          (u & 2) !== 0 && Xr(n);
        case 5:
          n.tag !== 5 && n.tag !== 27 || xr(n), Mu(
            a,
            n,
            u
          ), c && e === null && f & 4 && i0(n), Xu(n, n.return);
          break;
        case 6:
          xr(n);
          break;
        case 26:
          v = n.stateNode, n.memoizedState !== null || v === null || Et || eo(
            tf(v.ownerDocument),
            n.type,
            v
          ), Mu(
            a,
            n,
            u
          ), c && e === null && f & 4 && i0(n), Xu(n, n.return);
          break;
        case 12:
          Mu(
            a,
            n,
            u
          );
          break;
        case 31:
          Mu(
            a,
            n,
            u
          ), c && f & 4 && $r(a, n);
          break;
        case 13:
          Mu(
            a,
            n,
            u
          ), c && f & 4 && Ir(a, n);
          break;
        case 22:
          n.memoizedState === null && Mu(
            a,
            n,
            u
          ), Xu(n, n.return);
          break;
        case 30:
          Mu(
            a,
            n,
            u
          ), Xu(n, n.return);
          break;
        case 7:
          Xu(n, n.return);
        default:
          Mu(
            a,
            n,
            u
          );
      }
      t = t.sibling;
    }
  }
  function T0(l, t) {
    var u = null;
    l !== null && l.memoizedState !== null && l.memoizedState.cachePool !== null && (u = l.memoizedState.cachePool.pool), l = null, t.memoizedState !== null && t.memoizedState.cachePool !== null && (l = t.memoizedState.cachePool.pool), l !== u && (l != null && l.refCount++, u != null && Un(u));
  }
  function A0(l, t) {
    l = null, t.alternate !== null && (l = t.alternate.memoizedState.cache), t = t.memoizedState.cache, t !== l && (t.refCount++, l != null && Un(l));
  }
  function yu(l, t, u, e) {
    var a = (u & 335544064) === u;
    if (t.subtreeFlags & (a ? 10262 : 10256))
      for (t = t.child; t !== null; )
        tv(
          l,
          t,
          u,
          e
        ), t = t.sibling;
    else a && Vr(t);
  }
  function tv(l, t, u, e) {
    var a = (u & 335544064) === u;
    a && t.alternate === null && t.return !== null && t.return.alternate !== null && si(t);
    var n = t.flags;
    switch (t.tag) {
      case 0:
      case 11:
      case 15:
        yu(
          l,
          t,
          u,
          e
        ), n & 2048 && Zn(9, t);
        break;
      case 1:
        yu(
          l,
          t,
          u,
          e
        );
        break;
      case 3:
        yu(
          l,
          t,
          u,
          e
        ), a && h0 && (l = l.containerInfo, l = l.nodeType === 9 ? l.body : l.nodeName === "HTML" ? l.ownerDocument.body : l, l.style.viewTransitionName === "root" && (l.style.viewTransitionName = ""), l = l.ownerDocument.documentElement, l !== null && l.style.viewTransitionName === "none" && (l.style.viewTransitionName = "")), n & 2048 && (n = null, t.alternate !== null && (n = t.alternate.memoizedState.cache), t = t.memoizedState.cache, t !== n && (t.refCount++, n != null && Un(n)));
        break;
      case 12:
        if (n & 2048) {
          yu(
            l,
            t,
            u,
            e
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
          yu(
            l,
            t,
            u,
            e
          );
        break;
      case 31:
        yu(
          l,
          t,
          u,
          e
        );
        break;
      case 13:
        yu(
          l,
          t,
          u,
          e
        );
        break;
      case 23:
        break;
      case 22:
        f = t.stateNode, c = t.alternate, t.memoizedState !== null ? (a && c !== null && c.memoizedState === null && si(c), f._visibility & 2 ? yu(
          l,
          t,
          u,
          e
        ) : Fn(
          l,
          t
        )) : (a && c !== null && c.memoizedState !== null && si(t), f._visibility & 2 ? yu(
          l,
          t,
          u,
          e
        ) : (f._visibility |= 2, wa(
          l,
          t,
          u,
          e,
          (t.subtreeFlags & 10256) !== 0 || !1
        ))), n & 2048 && T0(c, t);
        break;
      case 24:
        yu(
          l,
          t,
          u,
          e
        ), n & 2048 && A0(t.alternate, t);
        break;
      case 30:
        a && (n = t.alternate, n !== null && (ju(n.child, !0), ju(t.child, !0))), yu(
          l,
          t,
          u,
          e
        );
        break;
      default:
        yu(
          l,
          t,
          u,
          e
        );
    }
  }
  function wa(l, t, u, e, a) {
    for (a = a && ((t.subtreeFlags & 10256) !== 0 || !1), t = t.child; t !== null; ) {
      var n = l, f = t, c = u, v = e, S = f.flags;
      switch (f.tag) {
        case 0:
        case 11:
        case 15:
          wa(
            n,
            f,
            c,
            v,
            a
          ), Zn(8, f);
          break;
        case 23:
          break;
        case 22:
          var A = f.stateNode;
          f.memoizedState !== null ? A._visibility & 2 ? wa(
            n,
            f,
            c,
            v,
            a
          ) : Fn(
            n,
            f
          ) : (A._visibility |= 2, wa(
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
          wa(
            n,
            f,
            c,
            v,
            a
          ), a && S & 2048 && A0(f.alternate, f);
          break;
        default:
          wa(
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
  function Fn(l, t) {
    if (t.subtreeFlags & 10256)
      for (t = t.child; t !== null; ) {
        var u = l, e = t, a = e.flags;
        switch (e.tag) {
          case 22:
            Fn(u, e), a & 2048 && T0(
              e.alternate,
              e
            );
            break;
          case 24:
            Fn(u, e), a & 2048 && A0(e.alternate, e);
            break;
          default:
            Fn(u, e);
        }
        t = t.sibling;
      }
  }
  var ya = 8192;
  function ga(l, t, u) {
    if (l.subtreeFlags & ya)
      for (l = l.child; l !== null; )
        uv(
          l,
          t,
          u
        ), l = l.sibling;
  }
  function uv(l, t, u) {
    switch (l.tag) {
      case 26:
        ga(
          l,
          t,
          u
        ), l.flags & ya && (l.memoizedState !== null ? fy(
          u,
          Ou,
          l.memoizedState,
          l.memoizedProps
        ) : (l = l.stateNode, (t & 335544128) === t && o1(u, l)));
        break;
      case 5:
        ga(
          l,
          t,
          u
        ), l.flags & ya && (l = l.stateNode, (t & 335544128) === t && o1(u, l));
        break;
      case 3:
      case 4:
        var e = Ou;
        Ou = tf(l.stateNode.containerInfo), ga(
          l,
          t,
          u
        ), Ou = e;
        break;
      case 22:
        l.memoizedState === null && (e = l.alternate, e !== null && e.memoizedState !== null ? (e = ya, ya = 16777216, ga(
          l,
          t,
          u
        ), ya = e) : ga(
          l,
          t,
          u
        ));
        break;
      case 30:
        if ((l.flags & ya) !== 0 && (e = l.memoizedProps.name, e != null && e !== "auto")) {
          var a = l.stateNode;
          a.paired = null, tu === null && (tu = /* @__PURE__ */ new Map()), tu.set(e, a);
        }
        ga(
          l,
          t,
          u
        );
        break;
      default:
        ga(
          l,
          t,
          u
        );
    }
  }
  function ev(l) {
    var t = l.alternate;
    if (t !== null && (l = t.child, l !== null)) {
      t.child = null;
      do
        t = l.sibling, l.sibling = null, l = t;
      while (l !== null);
    }
  }
  function wn(l) {
    var t = l.deletions;
    if ((l.flags & 16) !== 0) {
      if (t !== null)
        for (var u = 0; u < t.length; u++) {
          var e = t[u];
          Tt = e, nv(
            e,
            l
          );
        }
      ev(l);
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
        wn(l), l.flags & 2048 && Be(9, l, l.return);
        break;
      case 3:
        wn(l);
        break;
      case 12:
        wn(l);
        break;
      case 22:
        var t = l.stateNode;
        l.memoizedState !== null && t._visibility & 2 && (l.return === null || l.return.tag !== 13) ? (t._visibility &= -3, di(l)) : wn(l);
        break;
      default:
        wn(l);
    }
  }
  function di(l) {
    var t = l.deletions;
    if ((l.flags & 16) !== 0) {
      if (t !== null)
        for (var u = 0; u < t.length; u++) {
          var e = t[u];
          Tt = e, nv(
            e,
            l
          );
        }
      ev(l);
    }
    for (l = l.child; l !== null; ) {
      switch (t = l, t.tag) {
        case 0:
        case 11:
        case 15:
          Be(8, t, t.return), di(t);
          break;
        case 22:
          u = t.stateNode, u._visibility & 2 && (u._visibility &= -3, di(t));
          break;
        default:
          di(t);
      }
      l = l.sibling;
    }
  }
  function nv(l, t) {
    for (; Tt !== null; ) {
      var u = Tt;
      switch (u.tag) {
        case 0:
        case 11:
        case 15:
          Be(8, u, t);
          break;
        case 23:
        case 22:
          if (u.memoizedState !== null && u.memoizedState.cachePool !== null) {
            var e = u.memoizedState.cachePool.pool;
            e != null && e.refCount++;
          }
          break;
        case 24:
          Un(u.memoizedState.cache);
      }
      if (e = u.child, e !== null) e.return = u, Tt = e;
      else
        l: for (u = l; Tt !== null; ) {
          e = Tt;
          var a = e.sibling, n = e.return;
          if (wr(e), e === u) {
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
  var td = {
    getCacheForType: function(l) {
      var t = _t(ot), u = t.data.get(l);
      return u === void 0 && (u = l(), t.data.set(l, u)), u;
    },
    cacheSignal: function() {
      return _t(ot).controller.signal;
    }
  }, ud = typeof WeakMap == "function" ? WeakMap : Map, Tl = 0, Ul = null, fl = null, rl = 0, bl = 0, uu = null, Ye = !1, Wa = !1, b0 = !1, re = 0, Il = 0, xe = 0, ha = 0, yi = 0, eu = 0, $a = 0, Wn = null, Ft = null, _0 = !1, gi = 0, fv = 0, hi = 1 / 0, Si = null, qe = null, Ql = 0, Du = null, Sa = null, Zu = 0, z0 = 0, O0 = null, iv = null, Ia = null, ka = null, Pa = null, $n = 0, Ei = null;
  function au() {
    return (Tl & 2) !== 0 && rl !== 0 ? rl & -rl : B.T !== null ? Y0() : iu();
  }
  function cv() {
    if (eu === 0)
      if ((rl & 536870912) === 0 || al) {
        var l = Jl;
        Jl <<= 1, (Jl & 3932160) === 0 && (Jl = 262144), eu = l;
      } else eu = 536870912;
    return l = zt.current, l !== null && (l.flags |= 32), eu;
  }
  function ln(l, t) {
    if (t != null) {
      var u = l.stateNode, e = u.ref;
      e === null && (e = u.ref = Qv(
        te(l.memoizedProps, u)
      )), ka === null && (ka = []), ka.push(t.bind(null, e));
    }
  }
  function wt(l, t, u) {
    (l === Ul && (bl === 2 || bl === 9) || l.cancelPendingCommit !== null) && (tn(l, 0), Xe(
      l,
      rl,
      eu,
      !1
    )), gt(l, u), ((Tl & 2) === 0 || l !== Ul) && (l === Ul && ((Tl & 2) === 0 && (ha |= u), Il === 4 && Xe(
      l,
      rl,
      eu,
      !1
    )), Ku(l));
  }
  function ov(l, t, u) {
    if ((Tl & 6) !== 0) throw Error(o(327));
    var e = !u && (t & 127) === 0 && (t & l.expiredLanes) === 0 || tt(l, t), a = e ? nd(l, t) : D0(l, t, !0), n = e;
    do {
      if (a === 0) {
        Wa && !e && Xe(l, t, 0, !1);
        break;
      } else {
        if (u = l.current.alternate, n && !ed(u)) {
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
              a = Wn;
              var v = c.current.memoizedState.isDehydrated;
              if (v && (tn(c, f).flags |= 256), f = D0(
                c,
                f,
                !1
              ), f !== 2 && f !== 6) {
                if (b0 && !v) {
                  c.errorRecoveryDisabledLanes |= n, ha |= n, a = 4;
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
          tn(l, 0), Xe(l, t, 0, !0);
          break;
        }
        l: {
          switch (e = l, n = a, n) {
            case 0:
            case 1:
              throw Error(o(345));
            case 4:
              if ((t & 4194048) !== t && (t & 62914560) !== t)
                break;
            case 6:
              Xe(
                e,
                t,
                eu,
                !Ye
              );
              break l;
            case 2:
              Ft = null;
              break;
            case 3:
            case 5:
              break;
            default:
              throw Error(o(329));
          }
          if ((t & 62914560) === t && (a = gi + 300 - Ct(), 10 < a)) {
            if (Xe(
              e,
              t,
              eu,
              !Ye
            ), jl(e, 0, !0) !== 0) break l;
            Zu = t, e.timeoutHandle = J0(
              sv.bind(
                null,
                e,
                u,
                Ft,
                Si,
                _0,
                t,
                eu,
                ha,
                $a,
                Ye,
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
            e,
            u,
            Ft,
            Si,
            _0,
            t,
            eu,
            ha,
            $a,
            Ye,
            n,
            null,
            -0,
            0
          );
        }
      }
      break;
    } while (!0);
    Ku(l);
  }
  function sv(l, t, u, e, a, n, f, c, v, S, A, z, g, T) {
    l.timeoutHandle = -1;
    var R = t.subtreeFlags, x = (n & 335544064) === n;
    if (z = null, (x || R & 8192 || (R & 16785408) === 16785408) && (z = {
      stylesheets: null,
      count: 0,
      imgCount: 0,
      imgBytes: 0,
      suspenseyImages: [],
      waitingForImages: !0,
      waitingForViewTransition: !1,
      unsuspend: Yu
    }, tu = null, uv(
      t,
      n,
      z
    ), x && (R = z, x = l.containerInfo, x = (x.nodeType === 9 ? x : x.ownerDocument).__reactViewTransition, x != null && (R.count++, R.waitingForViewTransition = !0, R = af.bind(R), x.finished.then(R, R))), R = (n & 62914560) === n ? gi - Ct() : (n & 4194048) === n ? fv - Ct() : 0, R = iy(
      z,
      R
    ), R !== null)) {
      Zu = n, l.cancelPendingCommit = R(
        Sv.bind(
          null,
          l,
          t,
          n,
          u,
          e,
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
      ), Xe(l, n, f, !S);
      return;
    }
    Sv(
      l,
      t,
      n,
      u,
      e,
      a,
      f,
      c,
      v,
      S,
      A,
      z
    );
  }
  function ed(l) {
    for (var t = l; ; ) {
      var u = t.tag;
      if ((u === 0 || u === 11 || u === 15) && t.flags & 16384 && (u = t.updateQueue, u !== null && (u = u.stores, u !== null)))
        for (var e = 0; e < u.length; e++) {
          var a = u[e], n = a.getSnapshot;
          a = a.value;
          try {
            if (!Pt(n(), a)) return !1;
          } catch {
            return !1;
          }
        }
      if (u = t.child, t.subtreeFlags & 16384 && u !== null)
        u.return = t, t = u;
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
  function Xe(l, t, u, e) {
    t = Fl(l, t), t &= ~yi, t &= ~ha, l.suspendedLanes |= t, l.pingedLanes &= ~t, e && (l.warmLanes |= t), e = l.expirationTimes;
    for (var a = t; 0 < a; ) {
      var n = 31 - I(a), f = 1 << n;
      e[n] = -1, a &= ~f;
    }
    u !== 0 && ft(l, u, t);
  }
  function Ti() {
    return (Tl & 6) === 0 ? (In(0), !1) : !0;
  }
  function M0() {
    if (fl !== null) {
      if (bl === 0)
        var l = fl.return;
      else
        l = fl, ne = na = null, pc(l), La = null, pn = 0, l = fl;
      for (; l !== null; )
        Br(l.alternate, l), l = l.return;
      fl = null;
    }
  }
  function tn(l, t) {
    var u = l.timeoutHandle;
    return u !== -1 && (l.timeoutHandle = -1, Dd(u)), u = l.cancelPendingCommit, u !== null && (l.cancelPendingCommit = null, u()), Zu = 0, M0(), Ul = l, fl = u = ee(l.current, null), rl = t, bl = 0, uu = null, Ye = !1, Wa = tt(l, t), b0 = !1, $a = eu = yi = ha = xe = Il = 0, Ft = Wn = null, _0 = !1, re = Fl(l, t), Rf(), u;
  }
  function rv(l, t) {
    tl = null, B.H = Pf, t === ja || t === Gf ? (t = Ss(), bl = 3) : t === Ac ? (t = Ss(), bl = 4) : bl = t === Wc ? 8 : t !== null && typeof t == "object" && typeof t.then == "function" ? 6 : 1, uu = t, fl === null && (Il = 1, li(
      l,
      ru(t, l.current)
    ));
  }
  function vv() {
    var l = zt.current;
    return l === null ? !0 : (rl & 4194048) === rl ? Ht === null : (rl & 62914560) === rl || (rl & 536870912) !== 0 ? l === Ht : !1;
  }
  function mv() {
    var l = B.H;
    return B.H = Pf, l === null ? Pf : l;
  }
  function dv() {
    var l = B.A;
    return B.A = td, l;
  }
  function Ai() {
    Il = 4, Ye || (rl & 4194048) !== rl && zt.current !== null || (Wa = !0), (xe & 134217727) === 0 && (ha & 134217727) === 0 || Ul === null || Xe(
      Ul,
      rl,
      eu,
      !1
    );
  }
  function D0(l, t, u) {
    var e = Tl;
    Tl |= 2;
    var a = mv(), n = dv();
    (Ul !== l || rl !== t) && (Si = null, tn(l, t)), t = !1;
    var f = Il;
    l: do
      try {
        if (bl !== 0 && fl !== null) {
          var c = fl, v = uu;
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
              if (bl = 0, uu = null, un(l, c, v, S), u && Wa) {
                f = 0;
                break l;
              }
              break;
            default:
              S = bl, bl = 0, uu = null, un(l, c, v, S);
          }
        }
        ad(), f = Il;
        break;
      } catch (A) {
        rv(l, A);
      }
    while (!0);
    return t && l.shellSuspendCounter++, ne = na = null, Tl = e, B.H = a, B.A = n, fl === null && (Ul = null, rl = 0, Rf()), f;
  }
  function ad() {
    for (; fl !== null; ) yv(fl);
  }
  function nd(l, t) {
    var u = Tl;
    Tl |= 2;
    var e = mv(), a = dv();
    Ul !== l || rl !== t ? (Si = null, hi = Ct() + 500, tn(l, t)) : Wa = tt(
      l,
      t
    );
    l: do
      try {
        if (bl !== 0 && fl !== null) {
          t = fl;
          var n = uu;
          t: switch (bl) {
            case 1:
              bl = 0, uu = null, un(l, t, n, 1);
              break;
            case 2:
            case 9:
              if (gs(n)) {
                bl = 0, uu = null, gv(t);
                break;
              }
              t = function() {
                bl !== 2 && bl !== 9 || Ul !== l || (bl = 7), Ku(l);
              }, n.then(t, t);
              break l;
            case 3:
              bl = 7;
              break l;
            case 4:
              bl = 5;
              break l;
            case 7:
              gs(n) ? (bl = 0, uu = null, gv(t)) : (bl = 0, uu = null, un(l, t, n, 7));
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
                    bl = 0, uu = null;
                    var v = c.sibling;
                    if (v !== null) fl = v;
                    else {
                      var S = c.return;
                      S !== null ? (fl = S, bi(S)) : fl = null;
                    }
                    break t;
                  }
              }
              bl = 0, uu = null, un(l, t, n, 5);
              break;
            case 6:
              bl = 0, uu = null, un(l, t, n, 6);
              break;
            case 8:
              M0(), Il = 6;
              break l;
            default:
              throw Error(o(462));
          }
        }
        fd();
        break;
      } catch (A) {
        rv(l, A);
      }
    while (!0);
    return ne = na = null, B.H = e, B.A = a, Tl = u, fl !== null ? 0 : (Ul = null, rl = 0, Rf(), Il);
  }
  function fd() {
    for (; fl !== null && !Hu(); )
      yv(fl);
  }
  function yv(l) {
    var t = Ur(l.alternate, l, re);
    l.memoizedProps = l.pendingProps, t === null ? bi(l) : fl = t;
  }
  function gv(l) {
    var t = l, u = t.alternate;
    switch (t.tag) {
      case 15:
      case 0:
        t = zr(
          u,
          t,
          t.pendingProps,
          t.type,
          void 0,
          rl
        );
        break;
      case 11:
        t = zr(
          u,
          t,
          t.pendingProps,
          t.type.render,
          t.ref,
          rl
        );
        break;
      case 5:
        pc(t);
        var e = t;
        e === St && (al ? (pf(e), e.tag === 5 && e.stateNode != null && (pl = e.stateNode)) : (pf(e), al = !0));
      default:
        Br(u, t), t = fl = ns(t, re), t = Ur(u, t, re);
    }
    l.memoizedProps = l.pendingProps, t === null ? bi(l) : fl = t;
  }
  function un(l, t, u, e) {
    ne = na = null, pc(t), La = null, pn = 0;
    var a = t.return;
    try {
      if (Fm(
        l,
        a,
        t,
        u,
        rl
      )) {
        Il = 1, li(
          l,
          ru(u, l.current)
        ), fl = null;
        return;
      }
    } catch (n) {
      if (a !== null) throw fl = a, n;
      Il = 1, li(
        l,
        ru(u, l.current)
      ), fl = null;
      return;
    }
    t.flags & 32768 ? (al || e === 1 ? l = !0 : Wa || (rl & 536870912) !== 0 ? l = !1 : (Ye = l = !0, (e === 2 || e === 9 || e === 3 || e === 6) && (e = zt.current, e !== null && e.tag === 13 && (e.flags |= 16384))), hv(t, l)) : bi(t);
  }
  function bi(l) {
    var t = l;
    do {
      if ((t.flags & 32768) !== 0) {
        hv(
          t,
          Ye
        );
        return;
      }
      l = t.return;
      var u = Im(
        t.alternate,
        t,
        re
      );
      if (u !== null) {
        fl = u;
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
      var u = km(l.alternate, l);
      if (u !== null) {
        u.flags &= 32767, fl = u;
        return;
      }
      if (u = l.return, u !== null && (u.flags |= 32768, u.subtreeFlags = 0, u.deletions = null), !t && (l = l.sibling, l !== null)) {
        fl = l;
        return;
      }
      fl = l = u;
    } while (l !== null);
    Il = 6, fl = null;
  }
  function Sv(l, t, u, e, a, n, f, c, v, S, A, z) {
    l.cancelPendingCommit = null;
    do
      _i();
    while (Ql !== 0);
    if ((Tl & 6) !== 0) throw Error(o(327));
    if (t !== null) {
      if (t === l.current) throw Error(o(177));
      l === Ul && (fl = Ul = null, rl = 0), Sa = t, Du = l, Zu = u, O0 = a, iv = e, id(
        l,
        t,
        u,
        f,
        c,
        v,
        z
      );
    }
  }
  function id(l, t, u, e, a, n, f) {
    var c = t.lanes | t.childLanes;
    if (z0 = c, c |= cc, Ut(
      l,
      u,
      c,
      e,
      a,
      n
    ), ka = null, (u & 335544064) === u ? (Pa = Ym(l), e = 10262) : (Pa = null, e = 10256), (t.subtreeFlags & e) !== 0 || (t.flags & e) !== 0 ? (l.callbackNode = null, l.callbackPriority = 0, md(ge, function() {
      return U0(), null;
    })) : (l.callbackNode = null, l.callbackPriority = 0), ci = !1, e = (t.flags & 13878) !== 0, (t.subtreeFlags & 13878) !== 0 || e) {
      e = B.T, B.T = null, a = J.p, J.p = 2, n = Tl, Tl |= 4;
      try {
        Pm(l, t, u);
      } finally {
        Tl = n, J.p = a, B.T = e;
      }
    }
    Ql = 1, ci ? Ia = Bd(
      f,
      l.containerInfo,
      Pa,
      R0,
      N0,
      od,
      C0,
      U0,
      cd
    ) : (R0(), N0(), C0());
  }
  function cd(l) {
    if (Ql !== 0) {
      var t = Du.onRecoverableError;
      t(l, { componentStack: null });
    }
  }
  function od() {
    Ql === 3 && (Ql = 0, lv(Sa, Du), Ql = 4);
  }
  function R0() {
    if (Ql === 1) {
      Ql = 0;
      var l = Du, t = Sa, u = Zu, e = (t.flags & 13878) !== 0;
      if ((t.subtreeFlags & 13878) !== 0 || e) {
        e = B.T, B.T = null;
        var a = J.p;
        J.p = 2;
        var n = Tl;
        Tl |= 4;
        try {
          Jn = ri = !1, kr(t, l, u), u = V0;
          var f = Wo(l.containerInfo), c = u.focusedElem, v = u.selectionRange;
          if (f !== c && c && c.ownerDocument && wo(
            c.ownerDocument.documentElement,
            c
          )) {
            if (v !== null && ec(c)) {
              var S = v.start, A = v.end;
              if (A === void 0 && (A = S), "selectionStart" in c)
                c.selectionStart = S, c.selectionEnd = Math.min(
                  A,
                  c.value.length
                );
              else {
                var z = c.ownerDocument || document, g = z && z.defaultView || window;
                if (g.getSelection) {
                  var T = g.getSelection(), R = c.textContent.length, x = Math.min(v.start, R), ul = v.end === void 0 ? x : Math.min(v.end, R);
                  !T.extend && x > ul && (f = ul, ul = x, x = f);
                  var h = Fo(
                    c,
                    x
                  ), d = Fo(
                    c,
                    ul
                  );
                  if (h && d && (T.rangeCount !== 1 || T.anchorNode !== h.node || T.anchorOffset !== h.offset || T.focusNode !== d.node || T.focusOffset !== d.offset)) {
                    var E = z.createRange();
                    E.setStart(h.node, h.offset), T.removeAllRanges(), x > ul ? (T.addRange(E), T.extend(d.node, d.offset)) : (E.setEnd(d.node, d.offset), T.addRange(E));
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
          rn = !!Q0, V0 = Q0 = null;
        } finally {
          Tl = n, J.p = a, B.T = e;
        }
      }
      l.current = t, Ql = 2;
    }
  }
  function N0() {
    if (Ql === 2) {
      Ql = 0;
      var l = Du, t = Sa, u = (t.flags & 8772) !== 0;
      if ((t.subtreeFlags & 8772) !== 0 || u) {
        u = B.T, B.T = null;
        var e = J.p;
        J.p = 2;
        var a = Tl;
        Tl |= 4;
        try {
          Jr(l, t.alternate, t);
        } finally {
          Tl = a, J.p = e, B.T = u;
        }
      }
      Ql = 3;
    }
  }
  function C0() {
    if (Ql === 4 || Ql === 3) {
      Ql = 0;
      var l = Ia;
      Ia = null, mf();
      var t = Du, u = Sa, e = Zu, a = iv, n = (e & 335544064) === e ? 10262 : 10256;
      if ((u.subtreeFlags & n) !== 0 || (u.flags & n) !== 0 ? Ql = 5 : (Ql = 0, Sa = Du = null, Ev(t, t.pendingLanes)), n = t.pendingLanes, n === 0 && (qe = null), It(e), u = u.stateNode, G && typeof G.onCommitFiberRoot == "function")
        try {
          G.onCommitFiberRoot(
            Y,
            u,
            void 0,
            (u.current.flags & 128) === 128
          );
        } catch {
        }
      if (a !== null) {
        u = B.T, n = J.p, J.p = 2, B.T = null;
        try {
          for (var f = t.onRecoverableError, c = 0; c < a.length; c++) {
            var v = a[c];
            f(v.value, {
              componentStack: v.stack
            });
          }
        } finally {
          B.T = u, J.p = n;
        }
      }
      if (a = ka, f = Pa, Pa = null, a !== null && (ka = null, f === null && (f = []), l !== null))
        for (v = 0; v < a.length; v++)
          u = (0, a[v])(
            f
          ), u !== void 0 && l.finished.finally(u);
      (Zu & 3) !== 0 && _i(), Ku(t), n = t.pendingLanes, (e & 261930) !== 0 && (n & 42) !== 0 ? t === Ei ? $n++ : ($n = 0, Ei = t) : ($n = 0, Ei = null), In(0);
    }
  }
  function Ev(l, t) {
    (l.pooledCacheLanes &= t) === 0 && (t = l.pooledCache, t != null && (l.pooledCache = null, Un(t)));
  }
  function _i() {
    return Ia !== null && (Ia.skipTransition(), Ia = null), R0(), N0(), C0(), U0();
  }
  function U0() {
    if (Ql !== 5) return !1;
    var l = Du, t = z0;
    z0 = 0;
    var u = It(Zu), e = B.T, a = J.p;
    try {
      J.p = 32 > u ? 32 : u, B.T = null, u = O0, O0 = null;
      var n = Du, f = Zu;
      if (Ql = 0, Sa = Du = null, Zu = 0, (Tl & 6) !== 0) throw Error(o(331));
      var c = Tl;
      if (Tl |= 4, av(n.current), tv(
        n,
        n.current,
        f,
        u
      ), Tl = c, In(0, !1), G && typeof G.onPostCommitFiberRoot == "function")
        try {
          G.onPostCommitFiberRoot(Y, n);
        } catch {
        }
      return !0;
    } finally {
      J.p = a, B.T = e, Ev(l, t);
    }
  }
  function Tv(l, t, u) {
    t = ru(u, t), t = wc(l.stateNode, t, 2), l = Ne(l, t, 2), l !== null && (gt(l, 2), Ku(l));
  }
  function _l(l, t, u) {
    if (l.tag === 3)
      Tv(l, l, u);
    else
      for (; t !== null; ) {
        if (t.tag === 3) {
          Tv(
            t,
            l,
            u
          );
          break;
        } else if (t.tag === 1) {
          var e = t.stateNode;
          if (typeof t.type.getDerivedStateFromError == "function" || typeof e.componentDidCatch == "function" && (qe === null || !qe.has(e))) {
            l = ru(u, l), u = gr(2), e = Ne(t, u, 2), e !== null && (hr(
              u,
              e,
              t,
              l
            ), gt(e, 2), Ku(e));
            break;
          }
        }
        t = t.return;
      }
  }
  function H0(l, t, u) {
    var e = l.pingCache;
    if (e === null) {
      e = l.pingCache = new ud();
      var a = /* @__PURE__ */ new Set();
      e.set(t, a);
    } else
      a = e.get(t), a === void 0 && (a = /* @__PURE__ */ new Set(), e.set(t, a));
    a.has(u) || (b0 = !0, a.add(u), l = sd.bind(null, l, t, u), t.then(l, l));
  }
  function sd(l, t, u) {
    var e = l.pingCache;
    e !== null && e.delete(t), l.pingedLanes |= l.suspendedLanes & u, l.warmLanes &= ~u, Ul === l && (rl & u) === u && ((Il === 4 || Il === 3 && (rl & 62914560) === rl && 300 > Ct() - gi) && (Tl & 2) === 0 ? tn(l, 0) : yi |= u, $a === rl && ($a = 0)), Ku(l);
  }
  function Av(l, t) {
    t === 0 && (t = nt()), l = ua(l, t), l !== null && (gt(l, t), Ku(l));
  }
  function rd(l) {
    var t = l.memoizedState, u = 0;
    t !== null && (u = t.retryLane), Av(l, u);
  }
  function vd(l, t) {
    var u = 0;
    switch (l.tag) {
      case 31:
      case 13:
        var e = l.stateNode, a = l.memoizedState;
        a !== null && (u = a.retryLane);
        break;
      case 19:
        e = l.stateNode;
        break;
      case 22:
        e = l.stateNode._retryCache;
        break;
      default:
        throw Error(o(314));
    }
    e !== null && e.delete(t), Av(l, u);
  }
  function md(l, t) {
    return _a(l, t);
  }
  var en = null, an = null, B0 = !1, zi = !1, p0 = !1, Ge = 0;
  function Ku(l) {
    l !== an && l.next === null && (an === null ? en = an = l : an = an.next = l), zi = !0, B0 || (B0 = !0, yd());
  }
  function In(l, t) {
    if (!p0 && zi) {
      p0 = !0;
      do
        for (var u = !1, e = en; e !== null; ) {
          if (l !== 0) {
            var a = e.pendingLanes;
            if (a === 0) var n = 0;
            else {
              var f = e.suspendedLanes, c = e.pingedLanes;
              n = (1 << 31 - I(42 | l) + 1) - 1, n &= a & ~(f & ~c), n = n & 201326741 ? n & 201326741 | 1 : n ? n | 2 : 0;
            }
            n !== 0 && (u = !0, Ov(e, n));
          } else
            n = rl, n = jl(
              e,
              e === Ul ? n : 0,
              e.cancelPendingCommit !== null || e.timeoutHandle !== -1
            ), (n & 3) === 0 || tt(e, n) || (u = !0, Ov(e, n));
          e = e.next;
        }
      while (u);
      p0 = !1;
    }
  }
  function dd() {
    bv();
  }
  function bv() {
    zi = B0 = !1;
    var l = 0;
    Ge !== 0 && Md() && (l = Ge);
    for (var t = Ct(), u = null, e = en; e !== null; ) {
      var a = e.next, n = _v(e, t);
      n === 0 ? (e.next = null, u === null ? en = a : u.next = a, a === null && (an = u)) : (u = e, (l !== 0 || (n & 3) !== 0) && (zi = !0)), e = a;
    }
    Ql !== 0 && Ql !== 5 || In(l), Ge !== 0 && (Ge = 0);
  }
  function _v(l, t) {
    for (var u = l.suspendedLanes, e = l.pingedLanes, a = l.expirationTimes, n = l.pendingLanes & -62914561; 0 < n; ) {
      var f = 31 - I(n), c = 1 << f, v = a[f];
      v === -1 ? ((c & u) === 0 || (c & e) !== 0) && (a[f] = Ll(c, t)) : v <= t && (l.expiredLanes |= c), n &= ~c;
    }
    if (t = Ul, u = rl, u = jl(
      l,
      l === t ? u : 0,
      l.cancelPendingCommit !== null || l.timeoutHandle !== -1
    ), e = l.callbackNode, u === 0 || l === t && (bl === 2 || bl === 9) || l.cancelPendingCommit !== null)
      return e !== null && e !== null && Uu(e), l.callbackNode = null, l.callbackPriority = 0;
    if ((u & 3) === 0 || tt(l, u)) {
      if (t = u & -u, t === l.callbackPriority) return t;
      switch (e !== null && Uu(e), It(u)) {
        case 2:
        case 8:
          u = za;
          break;
        case 32:
          u = ge;
          break;
        case 268435456:
          u = hn;
          break;
        default:
          u = ge;
      }
      return e = zv.bind(null, l), u = _a(u, e), l.callbackPriority = t, l.callbackNode = u, t;
    }
    return e !== null && e !== null && Uu(e), l.callbackPriority = 2, l.callbackNode = null, 2;
  }
  function zv(l, t) {
    if (Ql !== 0 && Ql !== 5)
      return l.callbackNode = null, l.callbackPriority = 0, null;
    var u = l.callbackNode;
    if (_i() && l.callbackNode !== u)
      return null;
    var e = rl;
    return e = jl(
      l,
      l === Ul ? e : 0,
      l.cancelPendingCommit !== null || l.timeoutHandle !== -1
    ), e === 0 ? null : (ov(l, e, t), _v(l, Ct()), l.callbackNode != null && l.callbackNode === u ? zv.bind(null, l) : null);
  }
  function Ov(l, t) {
    if (_i()) return null;
    ov(l, t, !0);
  }
  function yd() {
    Rd(function() {
      (Tl & 6) !== 0 ? _a(
        $e,
        dd
      ) : bv();
    });
  }
  function Y0() {
    if (Ge === 0) {
      var l = ca;
      l === 0 && (l = ql, ql <<= 1, (ql & 261888) === 0 && (ql = 256)), Ge = l;
    }
    return Ge;
  }
  function Mv(l) {
    return l == null || typeof l == "symbol" || typeof l == "boolean" ? null : typeof l == "function" ? l : Tf(l);
  }
  function gd(l, t, u, e, a) {
    if (t === "submit" && u && u.stateNode === a) {
      var n = Mv(
        (a[El] || null).action
      ), f = e.submitter;
      f && (t = (t = f[El] || null) ? Mv(t.formAction) : f.getAttribute("formAction"), t !== null && (n = t, f = null));
      var c = new zf(
        "action",
        "action",
        null,
        e,
        a
      );
      l.push({
        event: c,
        listeners: [
          {
            instance: null,
            listener: function() {
              if (e.defaultPrevented) {
                if (Ge !== 0) {
                  var v = new FormData(a, f);
                  Vc(
                    u,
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
                  u,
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
  for (var x0 = 0; x0 < ic.length; x0++) {
    var q0 = ic[x0], hd = q0.toLowerCase(), Sd = q0[0].toUpperCase() + q0.slice(1);
    _u(
      hd,
      "on" + Sd
    );
  }
  _u(ko, "onAnimationEnd"), _u(Po, "onAnimationIteration"), _u(ls, "onAnimationStart"), _u("dblclick", "onDoubleClick"), _u("focusin", "onFocus"), _u("focusout", "onBlur"), _u(Dm, "onTransitionRun"), _u(Rm, "onTransitionStart"), _u(Nm, "onTransitionCancel"), _u(ts, "onTransitionEnd"), ku("onMouseEnter", ["mouseout", "mouseover"]), ku("onMouseLeave", ["mouseout", "mouseover"]), ku("onPointerEnter", ["pointerout", "pointerover"]), ku("onPointerLeave", ["pointerout", "pointerover"]), cu(
    "onChange",
    "change click focusin focusout input keydown keyup selectionchange".split(" ")
  ), cu(
    "onSelect",
    "focusout contextmenu dragend focusin keydown keyup mousedown mouseup selectionchange".split(
      " "
    )
  ), cu("onBeforeInput", [
    "compositionend",
    "keypress",
    "textInput",
    "paste"
  ]), cu(
    "onCompositionEnd",
    "compositionend focusout keydown keypress keyup mousedown".split(" ")
  ), cu(
    "onCompositionStart",
    "compositionstart focusout keydown keypress keyup mousedown".split(" ")
  ), cu(
    "onCompositionUpdate",
    "compositionupdate focusout keydown keypress keyup mousedown".split(" ")
  );
  var kn = "abort canplay canplaythrough durationchange emptied encrypted ended error loadeddata loadedmetadata loadstart pause play playing progress ratechange resize seeked seeking stalled suspend timeupdate volumechange waiting".split(
    " "
  ), Ed = new Set(
    "beforetoggle cancel close invalid load scroll scrollend toggle".split(" ").concat(kn)
  );
  function Dv(l, t) {
    t = (t & 4) !== 0;
    for (var u = 0; u < l.length; u++) {
      var e = l[u], a = e.event;
      e = e.listeners;
      l: {
        var n = void 0;
        if (t)
          for (var f = e.length - 1; 0 <= f; f--) {
            var c = e[f], v = c.instance, S = c.currentTarget;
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
          for (f = 0; f < e.length; f++) {
            if (c = e[f], v = c.instance, S = c.currentTarget, c = c.listener, v !== n && a.isPropagationStopped())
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
    var u = t[Ml];
    u === void 0 && (u = t[Ml] = /* @__PURE__ */ new Set());
    var e = l + "__bubble";
    u.has(e) || (Rv(t, l, 2, !1), u.add(e));
  }
  function X0(l, t, u) {
    var e = 0;
    t && (e |= 4), Rv(
      u,
      l,
      e,
      t
    );
  }
  var Oi = "_reactListening" + Math.random().toString(36).slice(2);
  function G0(l) {
    if (!l[Oi]) {
      l[Oi] = !0, Sn.forEach(function(u) {
        u !== "selectionchange" && (Ed.has(u) || X0(u, !1, l), X0(u, !0, l));
      });
      var t = l.nodeType === 9 ? l : l.ownerDocument;
      t === null || t[Oi] || (t[Oi] = !0, X0("selectionchange", !1, t));
    }
  }
  function Rv(l, t, u, e) {
    switch (h1(t)) {
      case 2:
        var a = ry;
        break;
      case 8:
        a = vy;
        break;
      default:
        a = no;
    }
    u = a.bind(
      null,
      t,
      u,
      l
    ), a = void 0, !Fi || t !== "touchstart" && t !== "touchmove" && t !== "wheel" || (a = !0), e ? a !== void 0 ? l.addEventListener(t, u, {
      capture: !0,
      passive: a
    }) : l.addEventListener(t, u, !0) : a !== void 0 ? l.addEventListener(t, u, {
      passive: a
    }) : l.addEventListener(t, u, !1);
  }
  function j0(l, t, u, e, a) {
    var n = e;
    if ((t & 1) === 0 && (t & 2) === 0 && e !== null)
      l: for (; ; ) {
        if (e === null) return;
        var f = e.tag;
        if (f === 3 || f === 4) {
          var c = e.stateNode.containerInfo;
          if (c === a) break;
          if (f === 4)
            for (f = e.return; f !== null; ) {
              var v = f.tag;
              if ((v === 3 || v === 4) && f.stateNode.containerInfo === a)
                return;
              f = f.return;
            }
          for (; c !== null; ) {
            if (f = Iu(c), f === null) return;
            if (v = f.tag, v === 5 || v === 6 || v === 26 || v === 27) {
              e = n = f;
              continue l;
            }
            c = c.parentNode;
          }
        }
        e = e.return;
      }
    Ro(function() {
      var S = n, A = Ki(u), z = [];
      l: {
        var g = us.get(l);
        if (g !== void 0) {
          var T = zf, R = l;
          switch (l) {
            case "keypress":
              if (bf(u) === 0) break l;
            case "keydown":
            case "keyup":
              T = em;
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
              if (u.button === 2) break l;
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
              T = K1;
              break;
            case "touchcancel":
            case "touchend":
            case "touchmove":
            case "touchstart":
              T = cm;
              break;
            case ko:
            case Po:
            case ls:
              T = w1;
              break;
            case ts:
              T = sm;
              break;
            case "scroll":
            case "scrollend":
              T = V1;
              break;
            case "wheel":
              T = vm;
              break;
            case "copy":
            case "cut":
            case "paste":
              T = $1;
              break;
            case "gotpointercapture":
            case "lostpointercapture":
            case "pointercancel":
            case "pointerdown":
            case "pointermove":
            case "pointerout":
            case "pointerover":
            case "pointerup":
              T = Bo;
              break;
            case "submit":
              T = fm;
              break;
            case "toggle":
            case "beforetoggle":
              T = dm;
          }
          var x = (t & 4) !== 0, ul = !x && (l === "scroll" || l === "scrollend"), h = x ? g !== null ? g + "Capture" : null : g;
          x = [];
          for (var d = S, E; d !== null; ) {
            var _ = d;
            if (E = _.stateNode, _ = _.tag, _ !== 5 && _ !== 26 && _ !== 27 || E === null || h === null || (_ = Tn(d, h), _ != null && x.push(
              Pn(d, _, E)
            )), ul) break;
            d = d.return;
          }
          0 < x.length && (g = new T(
            g,
            R,
            null,
            u,
            A
          ), z.push({ event: g, listeners: x }));
        }
      }
      if ((t & 7) === 0) {
        l: {
          if (T = l === "mouseover" || l === "pointerover", g = l === "mouseout" || l === "pointerout", T && u !== Zi && (R = u.relatedTarget || u.fromElement) && (Iu(R) || R[ut]))
            break l;
          (g || T) && (R = A.window === A ? A : (T = A.ownerDocument) ? T.defaultView || T.parentWindow : window, g ? (T = u.relatedTarget || u.toElement, g = S, T = T ? Iu(T) : null, T !== null && (ul = M(T), x = T.tag, T !== ul || x !== 5 && x !== 27 && x !== 6) && (T = null)) : (g = null, T = S), g !== T && (x = Uo, _ = "onMouseLeave", h = "onMouseEnter", d = "mouse", (l === "pointerout" || l === "pointerover") && (x = Bo, _ = "onPointerLeave", h = "onPointerEnter", d = "pointer"), ul = g == null ? R : Ie(g), E = T == null ? R : Ie(T), R = new x(
            _,
            d + "leave",
            g,
            u,
            A
          ), R.target = ul, R.relatedTarget = E, _ = null, Iu(A) === S && (x = new x(
            h,
            d + "enter",
            T,
            u,
            A
          ), x.target = E, x.relatedTarget = ul, _ = x), ul = _, x = g && T ? at(
            g,
            T,
            Td
          ) : null, g !== null && Nv(
            z,
            R,
            g,
            x,
            !1
          ), T !== null && ul !== null && Nv(
            z,
            ul,
            T,
            x,
            !0
          )));
        }
        l: {
          if (g = S ? Ie(S) : window, T = g.nodeName && g.nodeName.toLowerCase(), T === "select" || T === "input" && g.type === "file")
            var p = Lo;
          else if (Go(g))
            if (Qo)
              p = zm;
            else {
              p = bm;
              var vl = Am;
            }
          else
            T = g.nodeName, !T || T.toLowerCase() !== "input" || g.type !== "checkbox" && g.type !== "radio" ? S && Vi(S.elementType) && (p = Lo) : p = _m;
          if (p && (p = p(l, S))) {
            jo(
              z,
              p,
              u,
              A
            );
            break l;
          }
          vl && vl(l, g, S);
        }
        switch (vl = S ? Ie(S) : window, l) {
          case "focusin":
            (Go(vl) || vl.contentEditable === "true") && (Ha = vl, ac = S, Rn = null);
            break;
          case "focusout":
            Rn = ac = Ha = null;
            break;
          case "mousedown":
            nc = !0;
            break;
          case "contextmenu":
          case "mouseup":
          case "dragend":
            nc = !1, $o(z, u, A);
            break;
          case "selectionchange":
            if (Mm) break;
          case "keydown":
          case "keyup":
            $o(z, u, A);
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
          Ua ? qo(l, u) && (F = "onCompositionEnd") : l === "keydown" && u.keyCode === 229 && (F = "onCompositionStart");
        F && (po && u.locale !== "ko" && (Ua || F !== "onCompositionStart" ? F === "onCompositionEnd" && Ua && (j = No()) : (Te = A, wi = "value" in Te ? Te.value : Te.textContent, Ua = !0)), vl = Mi(S, F), 0 < vl.length && (F = new Ho(
          F,
          l,
          null,
          u,
          A
        ), z.push({ event: F, listeners: vl }), j ? F.data = j : (j = Xo(u), j !== null && (F.data = j)))), (j = gm ? hm(l, u) : Sm(l, u)) && (F = Mi(S, "onBeforeInput"), 0 < F.length && (vl = new Ho(
          "onBeforeInput",
          "beforeinput",
          null,
          u,
          A
        ), z.push({
          event: vl,
          listeners: F
        }), vl.data = j)), gd(
          z,
          l,
          S,
          u,
          A
        );
      }
      Dv(z, t);
    });
  }
  function Pn(l, t, u) {
    return {
      instance: l,
      listener: t,
      currentTarget: u
    };
  }
  function Mi(l, t) {
    for (var u = t + "Capture", e = []; l !== null; ) {
      var a = l, n = a.stateNode;
      if (a = a.tag, a !== 5 && a !== 26 && a !== 27 || n === null || (a = Tn(l, u), a != null && e.unshift(
        Pn(l, a, n)
      ), a = Tn(l, t), a != null && e.push(
        Pn(l, a, n)
      )), l.tag === 3) return e;
      l = l.return;
    }
    return [];
  }
  function Td(l) {
    if (l === null) return null;
    do
      l = l.return;
    while (l && l.tag !== 5 && l.tag !== 27);
    return l || null;
  }
  function Nv(l, t, u, e, a) {
    for (var n = t._reactName, f = []; u !== null && u !== e; ) {
      var c = u, v = c.alternate, S = c.stateNode;
      if (c = c.tag, v !== null && v === e) break;
      c !== 5 && c !== 26 && c !== 27 || S === null || (v = S, a ? (S = Tn(u, n), S != null && f.unshift(
        Pn(u, S, v)
      )) : a || (S = Tn(u, n), S != null && f.push(
        Pn(u, S, v)
      ))), u = u.return;
    }
    f.length !== 0 && l.push({ event: t, listeners: f });
  }
  var Ad = /\r\n?/g, bd = /\u0000|\uFFFD/g;
  function Cv(l) {
    return (typeof l == "string" ? l : "" + l).replace(Ad, `
`).replace(bd, "");
  }
  function Uv(l, t) {
    return t = Cv(t), Cv(l) === t;
  }
  function zl(l, t, u, e, a, n) {
    switch (u) {
      case "children":
        if (typeof e == "string")
          t === "body" || t === "textarea" && e === "" || Ra(l, e);
        else if (typeof e == "number" || typeof e == "bigint")
          t !== "body" && Ra(l, "" + e);
        else return;
        break;
      case "className":
        Ef(l, "class", e);
        break;
      case "tabIndex":
        Ef(l, "tabindex", e);
        break;
      case "dir":
      case "role":
      case "viewBox":
      case "width":
      case "height":
        Ef(l, u, e);
        break;
      case "style":
        Mo(l, e, n);
        return;
      case "data":
        if (t !== "object") {
          Ef(l, "data", e);
          break;
        }
      case "src":
      case "href":
        if (e === "" && (t !== "a" || u !== "href")) {
          l.removeAttribute(u);
          break;
        }
        if (e == null || typeof e == "function" || typeof e == "symbol" || typeof e == "boolean") {
          l.removeAttribute(u);
          break;
        }
        e = Tf(e), l.setAttribute(u, e);
        break;
      case "action":
      case "formAction":
        if (typeof e == "function") {
          l.setAttribute(
            u,
            "javascript:throw new Error('A React form was unexpectedly submitted. If you called form.submit() manually, consider using form.requestSubmit() instead. If you\\'re trying to use event.stopPropagation() in a submit event handler, consider also calling event.preventDefault().')"
          );
          break;
        } else
          typeof n == "function" && (u === "formAction" ? (t !== "input" && zl(l, t, "name", a.name, a, null), zl(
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
        if (e == null || typeof e == "symbol" || typeof e == "boolean") {
          l.removeAttribute(u);
          break;
        }
        e = Tf(e), l.setAttribute(u, e);
        break;
      case "onClick":
        e != null && (l.onclick = Yu);
        return;
      case "onScroll":
        e != null && il("scroll", l);
        return;
      case "onScrollEnd":
        e != null && il("scrollend", l);
        return;
      case "dangerouslySetInnerHTML":
        if (e != null) {
          if (typeof e != "object" || !("__html" in e))
            throw Error(o(61));
          if (u = e.__html, u != null) {
            if (a.children != null) throw Error(o(60));
            (n != null ? n.__html : void 0) !== u && (l.innerHTML = u);
          }
        }
        break;
      case "multiple":
        l.multiple = e && typeof e != "function" && typeof e != "symbol";
        break;
      case "muted":
        l.muted = e && typeof e != "function" && typeof e != "symbol";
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
        if (e == null || typeof e == "function" || typeof e == "boolean" || typeof e == "symbol") {
          l.removeAttribute("xlink:href");
          break;
        }
        u = Tf(e), l.setAttributeNS(
          "http://www.w3.org/1999/xlink",
          "xlink:href",
          u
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
        e != null && typeof e != "function" && typeof e != "symbol" ? l.setAttribute(u, e) : l.removeAttribute(u);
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
        e && typeof e != "function" && typeof e != "symbol" ? l.setAttribute(u, "") : l.removeAttribute(u);
        break;
      case "capture":
      case "download":
        e === !0 ? l.setAttribute(u, "") : e !== !1 && e != null && typeof e != "function" && typeof e != "symbol" ? l.setAttribute(u, e) : l.removeAttribute(u);
        break;
      case "cols":
      case "rows":
      case "size":
      case "span":
        e != null && typeof e != "function" && typeof e != "symbol" && !isNaN(e) && 1 <= e ? l.setAttribute(u, e) : l.removeAttribute(u);
        break;
      case "rowSpan":
      case "start":
        e == null || typeof e == "function" || typeof e == "symbol" || isNaN(e) ? l.removeAttribute(u) : l.setAttribute(u, e);
        break;
      case "popover":
        il("beforetoggle", l), il("toggle", l), Sf(l, "popover", e);
        break;
      case "xlinkActuate":
        Pu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:actuate",
          e
        );
        break;
      case "xlinkArcrole":
        Pu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:arcrole",
          e
        );
        break;
      case "xlinkRole":
        Pu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:role",
          e
        );
        break;
      case "xlinkShow":
        Pu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:show",
          e
        );
        break;
      case "xlinkTitle":
        Pu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:title",
          e
        );
        break;
      case "xlinkType":
        Pu(
          l,
          "http://www.w3.org/1999/xlink",
          "xlink:type",
          e
        );
        break;
      case "xmlBase":
        Pu(
          l,
          "http://www.w3.org/XML/1998/namespace",
          "xml:base",
          e
        );
        break;
      case "xmlLang":
        Pu(
          l,
          "http://www.w3.org/XML/1998/namespace",
          "xml:lang",
          e
        );
        break;
      case "xmlSpace":
        Pu(
          l,
          "http://www.w3.org/XML/1998/namespace",
          "xml:space",
          e
        );
        break;
      case "is":
        Sf(l, "is", e);
        break;
      case "innerText":
      case "textContent":
        return;
      default:
        if (!(2 < u.length) || u[0] !== "o" && u[0] !== "O" || u[1] !== "n" && u[1] !== "N")
          u = L1.get(u) || u, Sf(l, u, e);
        else return;
    }
    sl = !0;
  }
  function L0(l, t, u, e, a, n) {
    switch (u) {
      case "style":
        Mo(l, e, n);
        return;
      case "dangerouslySetInnerHTML":
        if (e != null) {
          if (typeof e != "object" || !("__html" in e))
            throw Error(o(61));
          if (u = e.__html, u != null) {
            if (a.children != null) throw Error(o(60));
            (n != null ? n.__html : void 0) !== u && (l.innerHTML = u);
          }
        }
        break;
      case "children":
        if (typeof e == "string") Ra(l, e);
        else if (typeof e == "number" || typeof e == "bigint")
          Ra(l, "" + e);
        else return;
        break;
      case "onScroll":
        e != null && il("scroll", l);
        return;
      case "onScrollEnd":
        e != null && il("scrollend", l);
        return;
      case "onClick":
        e != null && (l.onclick = Yu);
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
        if (!hf.hasOwnProperty(u))
          l: {
            if (u[0] === "o" && u[1] === "n" && (a = u.endsWith("Capture"), n = u.slice(2, a ? u.length - 7 : void 0), t = l[El] || null, t = t != null ? t[u] : null, typeof t == "function" && l.removeEventListener(n, t, a), typeof e == "function")) {
              typeof t != "function" && t !== null && (u in l ? l[u] = null : l.hasAttribute(u) && l.removeAttribute(u)), l.addEventListener(n, e, a);
              break l;
            }
            sl = !0, u in l ? l[u] = e : e === !0 ? l.setAttribute(u, "") : Sf(l, u, e);
          }
        return;
    }
    sl = !0;
  }
  function Dt(l, t, u) {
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
        var e = !1, a = !1, n;
        for (n in u)
          if (u.hasOwnProperty(n)) {
            var f = u[n];
            if (f != null)
              switch (n) {
                case "src":
                  e = !0;
                  break;
                case "srcSet":
                  a = !0;
                  break;
                case "children":
                case "dangerouslySetInnerHTML":
                  throw Error(o(137, t));
                default:
                  zl(l, t, n, f, u, null);
              }
          }
        a && zl(l, t, "srcSet", u.srcSet, u, null), e && zl(l, t, "src", u.src, u, null);
        return;
      case "input":
        il("invalid", l);
        var c = n = f = a = null, v = null, S = null;
        for (e in u)
          if (u.hasOwnProperty(e)) {
            var A = u[e];
            if (A != null)
              switch (e) {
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
                    throw Error(o(137, t));
                  break;
                default:
                  zl(l, t, e, A, u, null);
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
        il("invalid", l), e = f = n = null;
        for (a in u)
          if (u.hasOwnProperty(a) && (c = u[a], c != null))
            switch (a) {
              case "value":
                n = c;
                break;
              case "defaultValue":
                f = c;
                break;
              case "multiple":
                e = c;
              default:
                zl(l, t, a, c, u, null);
            }
        t = n, u = f, l.multiple = !!e, t != null ? Da(l, !!e, t, !1) : u != null && Da(l, !!e, u, !0);
        return;
      case "textarea":
        il("invalid", l), n = a = e = null;
        for (f in u)
          if (u.hasOwnProperty(f) && (c = u[f], c != null))
            switch (f) {
              case "value":
                e = c;
                break;
              case "defaultValue":
                a = c;
                break;
              case "children":
                n = c;
                break;
              case "dangerouslySetInnerHTML":
                if (c != null) throw Error(o(91));
                break;
              default:
                zl(l, t, f, c, u, null);
            }
        zo(l, e, a, n);
        return;
      case "option":
        for (v in u)
          if (u.hasOwnProperty(v) && (e = u[v], e != null))
            switch (v) {
              case "selected":
                l.selected = e && typeof e != "function" && typeof e != "symbol";
                break;
              default:
                zl(l, t, v, e, u, null);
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
        for (e = 0; e < kn.length; e++)
          il(kn[e], l);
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
        for (S in u)
          if (u.hasOwnProperty(S) && (e = u[S], e != null))
            switch (S) {
              case "children":
              case "dangerouslySetInnerHTML":
                throw Error(o(137, t));
              default:
                zl(l, t, S, e, u, null);
            }
        return;
      default:
        if (Vi(t)) {
          for (A in u)
            u.hasOwnProperty(A) && (e = u[A], e !== void 0 && L0(
              l,
              t,
              A,
              e,
              u,
              void 0
            ));
          return;
        }
    }
    for (c in u)
      u.hasOwnProperty(c) && (e = u[c], e != null && zl(l, t, c, e, u, null));
  }
  var _d = {};
  function zd(l, t, u, e) {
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
        for (T in u) {
          var z = u[T];
          if (u.hasOwnProperty(T) && z != null)
            switch (T) {
              case "checked":
                break;
              case "value":
                break;
              case "defaultValue":
                v = z;
              default:
                e.hasOwnProperty(T) || zl(l, t, T, null, e, z);
            }
        }
        for (var g in e) {
          var T = e[g];
          if (z = u[g], e.hasOwnProperty(g) && (T != null || z != null))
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
                  throw Error(o(137, t));
                break;
              default:
                T !== z && zl(
                  l,
                  t,
                  g,
                  T,
                  e,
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
        for (n in u)
          if (v = u[n], u.hasOwnProperty(n) && v != null)
            switch (n) {
              case "value":
                break;
              case "multiple":
                T = v;
              default:
                e.hasOwnProperty(n) || zl(
                  l,
                  t,
                  n,
                  null,
                  e,
                  v
                );
            }
        for (a in e)
          if (n = e[a], v = u[a], e.hasOwnProperty(a) && (n != null || v != null))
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
                  e,
                  v
                );
            }
        t = c, u = f, e = T, g != null ? Da(l, !!u, g, !1) : !!e != !!u && (t != null ? Da(l, !!u, t, !0) : Da(l, !!u, u ? [] : "", !1));
        return;
      case "textarea":
        T = g = null;
        for (c in u)
          if (a = u[c], u.hasOwnProperty(c) && a != null && !e.hasOwnProperty(c))
            switch (c) {
              case "value":
                break;
              case "children":
                break;
              default:
                zl(l, t, c, null, e, a);
            }
        for (f in e)
          if (a = e[f], n = u[f], e.hasOwnProperty(f) && (a != null || n != null))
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
                if (a != null) throw Error(o(91));
                break;
              default:
                a !== n && zl(l, t, f, a, e, n);
            }
        _o(l, g, T);
        return;
      case "option":
        for (var R in u)
          if (g = u[R], u.hasOwnProperty(R) && g != null && !e.hasOwnProperty(R))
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
                  e,
                  g
                );
            }
        for (v in e)
          if (g = e[v], T = u[v], e.hasOwnProperty(v) && g !== T && (g != null || T != null))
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
                  e,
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
        for (var x in u)
          g = u[x], u.hasOwnProperty(x) && g != null && !e.hasOwnProperty(x) && zl(l, t, x, null, e, g);
        for (S in e)
          if (g = e[S], T = u[S], e.hasOwnProperty(S) && g !== T && (g != null || T != null))
            switch (S) {
              case "children":
              case "dangerouslySetInnerHTML":
                if (g != null)
                  throw Error(o(137, t));
                break;
              default:
                zl(
                  l,
                  t,
                  S,
                  g,
                  e,
                  T
                );
            }
        return;
      default:
        if (Vi(t)) {
          for (var ul in u)
            g = u[ul], u.hasOwnProperty(ul) && g !== void 0 && !e.hasOwnProperty(ul) && L0(
              l,
              t,
              ul,
              void 0,
              e,
              g
            );
          for (A in e)
            g = e[A], T = u[A], !e.hasOwnProperty(A) || g === T || g === void 0 && T === void 0 || L0(
              l,
              t,
              A,
              g,
              e,
              T
            );
          return;
        }
    }
    for (var h in u)
      g = u[h], u.hasOwnProperty(h) && g != null && !e.hasOwnProperty(h) && zl(l, t, h, null, e, g);
    for (z in e)
      g = e[z], T = u[z], !e.hasOwnProperty(z) || g === T || g == null && T == null || zl(l, t, z, g, e, T);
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
  function Od() {
    if (typeof performance.getEntriesByType == "function") {
      for (var l = 0, t = 0, u = performance.getEntriesByType("resource"), e = 0; e < u.length; e++) {
        var a = u[e], n = a.transferSize, f = a.initiatorType, c = a.duration;
        if (n && c && Hv(f)) {
          for (f = 0, c = a.responseEnd, e += 1; e < u.length; e++) {
            var v = u[e], S = v.startTime;
            if (S > c) break;
            var A = v.transferSize, z = v.initiatorType;
            A && Hv(z) && (v = v.responseEnd, f += A * (v < c ? 1 : (c - S) / (v - S)));
          }
          if (--e, t += 8 * (n + f) / (a.duration / 1e3), l++, 10 < l) break;
        }
      }
      if (0 < l) return t / l / 1e6;
    }
    return navigator.connection && (l = navigator.connection.downlink, typeof l == "number") ? l : 5;
  }
  var Q0 = null, V0 = null;
  function lf(l) {
    return l.nodeType === 9 ? l : l.ownerDocument;
  }
  function Bv(l) {
    switch (l) {
      case "http://www.w3.org/2000/svg":
        return 1;
      case "http://www.w3.org/1998/Math/MathML":
        return 2;
      default:
        return 0;
    }
  }
  function pv(l, t) {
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
  function Yv(l, t, u, e) {
    return u = lf(
      u
    ).createElement(l), u[dl] = e, u[El] = t, Dt(u, l, t), ct(u), u;
  }
  function Z0(l, t) {
    return l === "textarea" || l === "noscript" || typeof t.children == "string" || typeof t.children == "number" || typeof t.children == "bigint" || typeof t.dangerouslySetInnerHTML == "object" && t.dangerouslySetInnerHTML !== null && t.dangerouslySetInnerHTML.__html != null;
  }
  var K0 = null;
  function Md() {
    var l = window.event;
    return l && l.type === "popstate" ? l === K0 ? !1 : (K0 = l, !0) : (K0 = null, !1);
  }
  var J0 = typeof setTimeout == "function" ? setTimeout : void 0, Dd = typeof clearTimeout == "function" ? clearTimeout : void 0, xv = typeof Promise == "function" ? Promise : void 0, qv = typeof requestAnimationFrame == "function" ? requestAnimationFrame : J0, Rd = typeof queueMicrotask == "function" ? queueMicrotask : typeof xv < "u" ? function(l) {
    return xv.resolve(null).then(l).catch(Nd);
  } : J0;
  function Nd(l) {
    setTimeout(function() {
      throw l;
    });
  }
  function je(l) {
    return l === "head";
  }
  function Xv(l, t) {
    var u = t, e = 0;
    do {
      var a = u.nextSibling;
      if (l.removeChild(u), a && a.nodeType === 8)
        if (u = a.data, u === "/$" || u === "/&") {
          if (e === 0) {
            l.removeChild(a), vn(t);
            return;
          }
          e--;
        } else if (u === "$" || u === "$?" || u === "$~" || u === "$!" || u === "&")
          e++;
        else if (u === "html")
          lo(
            l.ownerDocument.documentElement
          );
        else if (u === "head") {
          u = l.ownerDocument.head, lo(u);
          for (var n = u.firstChild; n; ) {
            var f = n.nextSibling, c = n.nodeName;
            n[pu] || c === "SCRIPT" || c === "STYLE" || c === "LINK" && n.rel.toLowerCase() === "stylesheet" || u.removeChild(n), n = f;
          }
        } else
          u === "body" && lo(l.ownerDocument.body);
      u = a;
    } while (u);
    vn(t);
  }
  function Gv(l, t) {
    var u = l;
    l = 0;
    do {
      var e = u.nextSibling;
      if (u.nodeType === 1 ? t ? (u._stashedDisplay = u.style.display, u.style.display = "none") : (u.style.display = u._stashedDisplay || "", u.getAttribute("style") === "" && u.removeAttribute("style")) : u.nodeType === 3 && (t ? (u._stashedText = u.nodeValue, u.nodeValue = "") : u.nodeValue = u._stashedText || ""), e && e.nodeType === 8)
        if (u = e.data, u === "/$") {
          if (l === 0) break;
          l--;
        } else
          u !== "$" && u !== "$?" && u !== "$~" && u !== "$!" || l++;
      u = e;
    } while (u);
  }
  function jv(l, t, u) {
    if (t = CSS.escape(t) !== t ? "r-" + btoa(t).replace(/=/g, "") : t, l.style.viewTransitionName = t, u != null && (l.style.viewTransitionClass = u), u = getComputedStyle(l), u.display === "inline") {
      if (t = l.getClientRects(), t.length === 1) var e = 1;
      else
        for (var a = e = 0; a < t.length; a++) {
          var n = t[a];
          0 < n.width && 0 < n.height && e++;
        }
      e === 1 && (l = l.style, l.display = t.length === 1 ? "inline-block" : "block", l.marginTop = "-" + u.paddingTop, l.marginBottom = "-" + u.paddingBottom);
    }
  }
  function Lv(l, t) {
    l = l.style, t = t.style;
    var u = t != null ? t.hasOwnProperty("viewTransitionName") ? t.viewTransitionName : t.hasOwnProperty("view-transition-name") ? t["view-transition-name"] : null : null;
    l.viewTransitionName = u == null || typeof u == "boolean" ? "" : ("" + u).trim(), u = t != null ? t.hasOwnProperty("viewTransitionClass") ? t.viewTransitionClass : t.hasOwnProperty("view-transition-class") ? t["view-transition-class"] : null : null, l.viewTransitionClass = u == null || typeof u == "boolean" ? "" : ("" + u).trim(), l.display === "inline-block" && (t == null ? l.display = l.margin = "" : (u = t.display, l.display = u == null || typeof u == "boolean" ? "" : u, u = t.margin, u != null ? l.margin = u : (u = t.hasOwnProperty("marginTop") ? t.marginTop : t["margin-top"], l.marginTop = u == null || typeof u == "boolean" ? "" : u, t = t.hasOwnProperty("marginBottom") ? t.marginBottom : t["margin-bottom"], l.marginBottom = t == null || typeof t == "boolean" ? "" : t)));
  }
  function Cd(l, t, u) {
    return u = u.ownerDocument.defaultView, {
      rect: l,
      abs: t.position === "absolute" || t.position === "fixed",
      clip: t.clipPath !== "none" || t.overflow !== "visible" || t.filter !== "none" || t.mask !== "none" || t.mask !== "none" || t.borderRadius !== "0px",
      view: 0 <= l.bottom && 0 <= l.right && l.top <= u.innerHeight && l.left <= u.innerWidth
    };
  }
  function F0(l) {
    var t = l.getBoundingClientRect(), u = getComputedStyle(l);
    return Cd(t, u, l);
  }
  function Ud(l) {
    return l.documentElement.clientHeight;
  }
  function Hd(l) {
    this.addEventListener("load", l), this.addEventListener("error", l);
  }
  function Bd(l, t, u, e, a, n, f, c, v) {
    var S = t.nodeType === 9 ? t : t.ownerDocument;
    try {
      var A = S.startViewTransition({
        update: function() {
          var g = S.defaultView, T = g.navigation && g.navigation.transition, R = S.fonts.status;
          e();
          var x = [];
          if (R === "loaded" && (Ud(S), S.fonts.status === "loading" && x.push(S.fonts.ready)), R = x.length, l !== null)
            for (var ul = l.suspenseyImages, h = 0, d = 0; d < ul.length; d++) {
              var E = ul[d];
              if (!E.complete) {
                var _ = E.getBoundingClientRect();
                if (0 < _.bottom && 0 < _.right && _.top < g.innerHeight && _.left < g.innerWidth) {
                  if (h += c1(E), h > Ni) {
                    x.length = R;
                    break;
                  }
                  E = new Promise(
                    Hd.bind(E)
                  ), x.push(E);
                }
              }
            }
          if (0 < x.length)
            return g = Promise.race([
              Promise.all(x),
              new Promise(function(p) {
                return setTimeout(p, 500);
              })
            ]).then(a, a), (T ? Promise.allSettled([T.finished, g]) : g).then(n, n);
          if (a(), T)
            return T.finished.then(
              n,
              n
            );
          n();
        },
        types: u
      });
      S.__reactViewTransition = A;
      var z = [];
      return A.ready.then(
        function() {
          for (var g = S.documentElement.getAnimations({
            subtree: !0
          }), T = 0; T < g.length; T++) {
            var R = g[T], x = R.effect, ul = x.pseudoElement;
            if (ul != null && ul.startsWith("::view-transition")) {
              z.push(R), R = x.getKeyframes();
              for (var h = ul = void 0, d = !0, E = 0; E < R.length; E++) {
                var _ = R[E], p = _.width;
                if (ul === void 0) ul = p;
                else if (ul !== p) {
                  d = !1;
                  break;
                }
                if (p = _.height, h === void 0) h = p;
                else if (h !== p) {
                  d = !1;
                  break;
                }
                delete _.width, delete _.height, _.transform === "none" && delete _.transform;
              }
              d && ul !== void 0 && h !== void 0 && (x.setKeyframes(R), d = getComputedStyle(
                x.target,
                x.pseudoElement
              ), d.width !== ul || d.height !== h) && (d = R[0], d.width = ul, d.height = h, d = R[R.length - 1], d.width = ul, d.height = h, x.setKeyframes(R));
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
            e(), a(), f();
          }
        }
      ), A.finished.finally(function() {
        for (var g = 0; g < z.length; g++)
          z[g].cancel();
        S.__reactViewTransition === A && (S.__reactViewTransition = null), c();
      }), A;
    } catch {
      return e(), a(), f(), null;
    }
  }
  function Ea(l, t) {
    this._scope = document.documentElement, this._selector = "::view-transition-" + l + "(" + t + ")";
  }
  Ea.prototype.animate = function(l, t) {
    return t = typeof t == "number" ? { duration: t } : P({}, t), t.pseudoElement = this._selector, this._scope.animate(l, t);
  }, Ea.prototype.getAnimations = function() {
    for (var l = this._scope, t = this._selector, u = l.getAnimations({ subtree: !0 }), e = [], a = 0; a < u.length; a++) {
      var n = u[a].effect;
      n !== null && n.target === l && n.pseudoElement === t && e.push(u[a]);
    }
    return e;
  }, Ea.prototype.getComputedStyle = function() {
    return getComputedStyle(this._scope, this._selector);
  };
  function Qv(l) {
    return {
      name: l,
      group: new Ea("group", l),
      imagePair: new Ea("image-pair", l),
      old: new Ea("old", l),
      new: new Ea("new", l)
    };
  }
  function nu(l) {
    this._fragmentFiber = l, this._observers = this._eventListeners = null;
  }
  nu.prototype.addEventListener = function(l, t, u) {
    var e = null, a = null;
    if (!(u != null && typeof u != "boolean" && (e = u.signal || null, e !== null && e.aborted))) {
      this._eventListeners === null && (this._eventListeners = []);
      var n = this._eventListeners;
      if (Zv(n, l, t, u) === -1) {
        var f = this, c = t;
        u != null && typeof u != "boolean" && u.once === !0 && (c = function(v) {
          f.removeEventListener(
            l,
            t,
            u
          ), typeof t == "function" ? t.call(this, v) : t.handleEvent(v);
        }), e !== null && (a = f.removeEventListener.bind(
          f,
          l,
          t,
          u
        ), e.addEventListener("abort", a, { once: !0 }), a = e.removeEventListener.bind(e, "abort", a)), e = nn(u), n.push({
          type: l,
          listener: t,
          optionsOrUseCapture: u,
          attachedListener: c,
          cleanup: a
        }), b(
          this._fragmentFiber.child,
          !1,
          pd,
          l,
          c,
          e
        );
      }
      this._eventListeners = n;
    }
  };
  function pd(l, t, u, e) {
    return cl(l).addEventListener(
      t,
      u,
      e
    ), !1;
  }
  nu.prototype.removeEventListener = function(l, t, u) {
    var e = this._eventListeners;
    if (e !== null && (t = Zv(
      e,
      l,
      t,
      u
    ), t !== -1)) {
      var a = e[t];
      u = a.attachedListener;
      var n = a.cleanup;
      a = nn(a.optionsOrUseCapture), b(
        this._fragmentFiber.child,
        !1,
        Yd,
        l,
        u,
        a
      ), e.splice(t, 1), n !== null && n();
    }
  };
  function Yd(l, t, u, e) {
    return cl(l).removeEventListener(
      t,
      u,
      e
    ), !1;
  }
  function nn(l) {
    return l != null && typeof l != "boolean" && (l.once === !0 || l.signal instanceof AbortSignal) ? { capture: l.capture, passive: l.passive } : l;
  }
  function Vv(l) {
    return l == null ? "c=0" : typeof l == "boolean" ? "c=" + (l ? "1" : "0") : "c=" + (l.capture ? "1" : "0");
  }
  function Zv(l, t, u, e) {
    if (l.length === 0) return -1;
    e = Vv(e);
    for (var a = 0; a < l.length; a++) {
      var n = l[a];
      if (n.type === t && n.listener === u && Vv(n.optionsOrUseCapture) === e)
        return a;
    }
    return -1;
  }
  nu.prototype.dispatchEvent = function(l) {
    var t = H(
      this._fragmentFiber
    );
    if (t === null) return !0;
    t = cl(t);
    var u = this._eventListeners;
    if (u !== null && 0 < u.length || !l.bubbles) {
      var e = t.nodeType === 9 ? t.createComment("") : document.createTextNode("");
      if (u)
        for (var a = 0; a < u.length; a++) {
          var n = u[a];
          e.addEventListener(
            n.type,
            n.attachedListener,
            nn(n.optionsOrUseCapture)
          );
        }
      if (t.appendChild(e), l = e.dispatchEvent(l), u)
        for (a = 0; a < u.length; a++)
          n = u[a], e.removeEventListener(
            n.type,
            n.attachedListener,
            nn(n.optionsOrUseCapture)
          );
      return t.removeChild(e), l;
    }
    return t.dispatchEvent(l);
  }, nu.prototype.focus = function(l) {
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
    return l.tag === 6 ? !1 : (l = cl(l), Fd(l, t));
  }
  nu.prototype.focusLast = function(l) {
    var t = [];
    b(
      this._fragmentFiber.child,
      !0,
      w0,
      t,
      void 0,
      void 0
    );
    for (var u = t.length - 1; 0 <= u && !Kv(t[u], l); u--) ;
  };
  function w0(l, t) {
    return t.push(l), !1;
  }
  nu.prototype.blur = function() {
    var l = H(
      this._fragmentFiber
    );
    l !== null && (l = cl(l), l = lf(l).activeElement, l !== null && b(
      this._fragmentFiber.child,
      !1,
      xd,
      l,
      void 0,
      void 0
    ));
  };
  function xd(l, t) {
    return l.tag === 6 ? !1 : (l = cl(l), l === t || l.contains(t) ? (t.blur(), !0) : !1);
  }
  nu.prototype.observeUsing = function(l) {
    this._observers === null && (this._observers = /* @__PURE__ */ new Set()), this._observers.add(l), b(
      this._fragmentFiber.child,
      !1,
      qd,
      l,
      void 0,
      void 0
    );
  };
  function qd(l, t) {
    return l.tag === 6 || (l = cl(l), t.observe(l)), !1;
  }
  nu.prototype.unobserveUsing = function(l) {
    var t = this._observers;
    if (t !== null && t.has(l)) {
      t.delete(l), b(
        this._fragmentFiber.child,
        !1,
        Xd,
        l,
        void 0,
        void 0
      );
      for (var u = t = 0; u < Ru.length; u++) {
        var e = Ru[u];
        e.fragmentInstance === this && e.observer === l ? l.unobserve(e.instance) : Ru[t++] = e;
      }
      Ru.length = t;
    }
  };
  function Xd(l, t) {
    return l.tag === 6 || (l = cl(l), t.unobserve(l)), !1;
  }
  var Ru = [], W0 = !1;
  function Gd(l, t, u) {
    Ru.push({
      fragmentInstance: l,
      observer: t,
      instance: u
    }), W0 || (W0 = !0, wd(function() {
      W0 = !1;
      var e = Ru;
      Ru = [];
      for (var a = 0; a < e.length; a++) {
        var n = e[a];
        n.observer.unobserve(n.instance);
      }
    }));
  }
  nu.prototype.getClientRects = function() {
    var l = [];
    return b(
      this._fragmentFiber.child,
      !1,
      jd,
      l,
      void 0,
      void 0
    ), l;
  };
  function jd(l, t) {
    if (l.tag === 6) {
      l = l.stateNode;
      var u = l.ownerDocument.createRange();
      u.selectNodeContents(l), t.push.apply(t, u.getClientRects());
    } else
      l = cl(l), t.push.apply(t, l.getClientRects());
    return !1;
  }
  nu.prototype.getRootNode = function(l) {
    var t = H(
      this._fragmentFiber
    );
    return t === null ? this : cl(t).getRootNode(l);
  }, nu.prototype.compareDocumentPosition = function(l) {
    var t = H(
      this._fragmentFiber
    );
    if (t === null) return Node.DOCUMENT_POSITION_DISCONNECTED;
    var u = [];
    b(
      this._fragmentFiber.child,
      !1,
      w0,
      u,
      void 0,
      void 0
    );
    var e = cl(t);
    if (u.length === 0) {
      if (u = e, el(this._fragmentFiber)) {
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
        t != null && (u = t);
      }
      t = this._fragmentFiber;
      var a = e = u.compareDocumentPosition(l);
      return u === l ? a = Node.DOCUMENT_POSITION_CONTAINS : e & Node.DOCUMENT_POSITION_CONTAINED_BY && (u = xl(t)[1], u === null ? a = Node.DOCUMENT_POSITION_PRECEDING : (l = cl(u).compareDocumentPosition(
        l
      ), a = l === 0 || l & Node.DOCUMENT_POSITION_FOLLOWING ? Node.DOCUMENT_POSITION_FOLLOWING : Node.DOCUMENT_POSITION_PRECEDING)), a |= Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC;
    }
    t = cl(u[0]), a = cl(u[u.length - 1]);
    var n = el(this._fragmentFiber) ? t.parentElement : e;
    if (n == null)
      return Node.DOCUMENT_POSITION_DISCONNECTED;
    e = n.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_CONTAINED_BY, n = n.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_CONTAINED_BY;
    var f = t.compareDocumentPosition(l), c = a.compareDocumentPosition(l), v = f & Node.DOCUMENT_POSITION_CONTAINED_BY || c & Node.DOCUMENT_POSITION_CONTAINED_BY;
    return c = e && n && f & Node.DOCUMENT_POSITION_FOLLOWING && c & Node.DOCUMENT_POSITION_PRECEDING, t = e && t === l || n && a === l || v || c ? Node.DOCUMENT_POSITION_CONTAINED_BY : !e && t === l || !n && a === l ? Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC : f, t & Node.DOCUMENT_POSITION_DISCONNECTED || t & Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC || Ld(
      t,
      this._fragmentFiber,
      u[0],
      u[u.length - 1],
      l
    ) ? t : Node.DOCUMENT_POSITION_IMPLEMENTATION_SPECIFIC;
  };
  function Ld(l, t, u, e, a) {
    var n = Iu(a);
    if (l & Node.DOCUMENT_POSITION_CONTAINED_BY) {
      if (u = !!n)
        l: {
          for (; n !== null; ) {
            if (n.tag === 7 && (n === t || n.alternate === t)) {
              u = !0;
              break l;
            }
            n = n.return;
          }
          u = !1;
        }
      return u;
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
    return l & Node.DOCUMENT_POSITION_PRECEDING ? ((t = !!n) && !(t = n === u) && (t = at(
      u,
      n,
      Bt
    ), t === null ? t = !1 : (b(
      t,
      !0,
      Wt,
      n,
      u
    ), n = kl, kl = null, t = n !== null)), t) : l & Node.DOCUMENT_POSITION_FOLLOWING ? ((t = !!n) && !(t = n === e) && (t = at(
      e,
      n,
      Bt
    ), t === null ? t = !1 : (b(
      t,
      !0,
      Nt,
      n,
      e
    ), n = kl, Vl = kl = null, t = n !== null)), t) : !1;
  }
  function Jv(l, t) {
    var u = l.ownerDocument.createRange();
    u.selectNodeContents(l), l = u.getBoundingClientRect(), window.scrollTo(
      window.scrollX + l.left,
      t ? window.scrollY + l.top : window.scrollY + l.bottom - window.innerHeight
    );
  }
  nu.prototype.scrollIntoView = function(l) {
    if (typeof l == "object") throw Error(o(566));
    var t = [];
    b(
      this._fragmentFiber.child,
      !1,
      w0,
      t,
      void 0,
      void 0
    );
    var u = l !== !1;
    if (t.length === 0) {
      var e = xl(
        this._fragmentFiber
      );
      if (e = u ? e[1] || e[0] || H(this._fragmentFiber) : e[0] || e[1], e === null) return;
      if (e.tag === 6) {
        l = cl(e), Jv(l, u);
        return;
      }
      if (e = cl(e), e.nodeType !== 9) {
        if (e.nodeType === 11) {
          u = "host" in e ? e.host : null, u !== null && u.scrollIntoView(l);
          return;
        }
        e.scrollIntoView(l);
      }
    }
    for (e = u ? t.length - 1 : 0; e !== (u ? -1 : t.length); ) {
      var a = t[e];
      a.tag === 6 ? (a = cl(a), Jv(a, u)) : cl(a).scrollIntoView(l), e += u ? -1 : 1;
    }
  };
  function Qd(l, t) {
    return l = cl(l), Fv(l, t), !1;
  }
  function Fv(l, t) {
    l.reactFragments == null && (l.reactFragments = /* @__PURE__ */ new Set()), l.reactFragments.add(t);
  }
  function wv(l, t) {
    var u = t._eventListeners;
    if (u !== null)
      for (var e = 0; e < u.length; e++) {
        var a = u[e];
        l.addEventListener(
          a.type,
          a.attachedListener,
          nn(a.optionsOrUseCapture)
        );
      }
    l.nodeType !== 3 && (u = t._observers, u !== null && u.forEach(function(n) {
      for (var f = 0, c = 0; c < Ru.length; c++) {
        var v = Ru[c];
        (v.fragmentInstance !== t || v.observer !== n || v.instance !== l) && (Ru[f++] = v);
      }
      Ru.length = f, n.observe(l);
    }), Fv(l, t));
  }
  function Vd(l, t) {
    var u = t._eventListeners;
    if (u !== null)
      for (var e = 0; e < u.length; e++) {
        var a = u[e];
        l.removeEventListener(
          a.type,
          a.attachedListener,
          nn(a.optionsOrUseCapture)
        );
      }
    l.nodeType !== 3 && (u = t._observers, u !== null && u.forEach(function(n) {
      typeof n.rootMargin == "string" ? Gd(
        t,
        n,
        l
      ) : n.unobserve(l);
    }), l.reactFragments != null && l.reactFragments.delete(t));
  }
  function $0(l) {
    var t = l.firstChild;
    for (t && t.nodeType === 10 && (t = t.nextSibling); t; ) {
      var u = t;
      switch (t = t.nextSibling, u.nodeName) {
        case "HTML":
        case "HEAD":
        case "BODY":
          $0(u), bu(u);
          continue;
        case "SCRIPT":
        case "STYLE":
          continue;
        case "LINK":
          if (u.rel.toLowerCase() === "stylesheet") continue;
      }
      l.removeChild(u);
    }
  }
  function Zd(l, t, u, e) {
    for (; l.nodeType === 1; ) {
      var a = u;
      if (l.nodeName.toLowerCase() !== t.toLowerCase()) {
        if (!e && (l.nodeName !== "INPUT" || l.type !== "hidden"))
          break;
      } else if (e) {
        if (!l[pu])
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
      if (l = gu(l.nextSibling), l === null) break;
    }
    return null;
  }
  function Kd(l, t, u) {
    if (t === "") return null;
    for (; l.nodeType !== 3; )
      if ((l.nodeType !== 1 || l.nodeName !== "INPUT" || l.type !== "hidden") && !u || (l = gu(l.nextSibling), l === null)) return null;
    return l;
  }
  function Wv(l, t) {
    for (; l.nodeType !== 8; )
      if ((l.nodeType !== 1 || l.nodeName !== "INPUT" || l.type !== "hidden") && !t || (l = gu(l.nextSibling), l === null)) return null;
    return l;
  }
  function I0(l) {
    return l.data === "$?" || l.data === "$~";
  }
  function k0(l) {
    return l.data === "$!" || l.data === "$?" && l.ownerDocument.readyState !== "loading";
  }
  function Jd(l, t) {
    var u = l.ownerDocument;
    if (l.data === "$~") l._reactRetry = t;
    else if (l.data !== "$?" || u.readyState !== "loading")
      t();
    else {
      var e = function() {
        t(), u.removeEventListener("DOMContentLoaded", e);
      };
      u.addEventListener("DOMContentLoaded", e), l._reactRetry = e;
    }
  }
  function gu(l) {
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
        var u = l.data;
        if (u === "/$" || u === "/&") {
          if (t === 0)
            return gu(l.nextSibling);
          t--;
        } else
          u !== "$" && u !== "$!" && u !== "$?" && u !== "$~" && u !== "&" || t++;
      }
      l = l.nextSibling;
    }
    return null;
  }
  function Iv(l) {
    l = l.previousSibling;
    for (var t = 0; l; ) {
      if (l.nodeType === 8) {
        var u = l.data;
        if (u === "$" || u === "$!" || u === "$?" || u === "$~" || u === "&") {
          if (t === 0) return l;
          t--;
        } else u !== "/$" && u !== "/&" || t++;
      }
      l = l.previousSibling;
    }
    return null;
  }
  function Fd(l, t) {
    function u() {
      e = !0;
    }
    if (l.ownerDocument.activeElement === l) return !0;
    var e = !1;
    try {
      l.ownerDocument.addEventListener("focus", u, !0), (l.focus || HTMLElement.prototype.focus).call(l, t);
    } finally {
      l.ownerDocument.removeEventListener("focus", u, !0);
    }
    return e;
  }
  function wd(l) {
    qv(function() {
      qv(function(t) {
        return l(t);
      });
    });
  }
  function kv(l, t, u) {
    switch (t = lf(u), l) {
      case "html":
        if (l = t.documentElement, !l) throw Error(o(452));
        return l;
      case "head":
        if (l = t.head, !l) throw Error(o(453));
        return l;
      case "body":
        if (l = t.body, !l) throw Error(o(454));
        return l;
      default:
        throw Error(o(451));
    }
  }
  function Pv(l, t, u) {
    for (var e in u) {
      var a = u[e];
      u.hasOwnProperty(e) && a != null && zl(l, t, e, null, _d, a);
    }
    u.dangerouslySetInnerHTML != null && (l.textContent = ""), l.onclick === Yu && (l.onclick = null), bu(l);
  }
  function lo(l) {
    for (var t = l.attributes; t.length; )
      l.removeAttributeNode(t[0]);
    bu(l);
  }
  var hu = /* @__PURE__ */ new Map(), l1 = /* @__PURE__ */ new Set();
  function tf(l) {
    if (typeof l.getRootNode == "function") {
      var t = l.getRootNode();
      if (t.nodeType === 9 || t.nodeType === 11) return t;
    }
    return l.nodeType === 9 ? l : l.ownerDocument;
  }
  var ve = J.d;
  J.d = {
    f: Wd,
    r: $d,
    D: Id,
    C: kd,
    L: Pd,
    m: ly,
    X: uy,
    S: ty,
    M: ey
  };
  function Wd() {
    var l = ve.f(), t = Ti();
    return l || t;
  }
  function $d(l) {
    var t = Se(l);
    t !== null && t.tag === 5 && t.type === "form" ? ur(t) : ve.r(l);
  }
  var fn = typeof document > "u" ? null : document;
  function t1(l, t, u) {
    var e = fn;
    if (e && typeof t == "string" && t) {
      var a = ou(t);
      a = 'link[rel="' + l + '"][href="' + a + '"]', typeof u == "string" && (a += '[crossorigin="' + u + '"]'), l1.has(a) || (l1.add(a), l = { rel: l, crossOrigin: u, href: t }, e.querySelector(a) === null && (t = e.createElement("link"), Dt(t, "link", l), ct(t), e.head.appendChild(t)));
    }
  }
  function Id(l) {
    ve.D(l), t1("dns-prefetch", l, null);
  }
  function kd(l, t) {
    ve.C(l, t), t1("preconnect", l, t);
  }
  function Pd(l, t, u) {
    ve.L(l, t, u);
    var e = fn;
    if (e && l && t) {
      var a = 'link[rel="preload"][as="' + ou(t) + '"]';
      t === "image" && u && u.imageSrcSet ? (a += '[imagesrcset="' + ou(
        u.imageSrcSet
      ) + '"]', typeof u.imageSizes == "string" && (a += '[imagesizes="' + ou(
        u.imageSizes
      ) + '"]')) : a += '[href="' + ou(l) + '"]';
      var n = a;
      switch (t) {
        case "style":
          n = cn(l);
          break;
        case "script":
          n = on(l);
      }
      if (!(hu.has(n) || (l = P(
        {
          rel: "preload",
          href: t === "image" && u && u.imageSrcSet ? void 0 : l,
          as: t
        },
        u
      ), hu.set(n, l), e.querySelector(a) !== null || t === "style" && e.querySelector(uf(n)) || t === "script" && e.querySelector(ef(n))))) {
        var f = e.createElement("link");
        Dt(f, "link", l), t === "style" && (f[Au] = !0, f.onload = f.onerror = function() {
          gf(f);
        }), ct(f), e.head.appendChild(f);
      }
    }
  }
  function ly(l, t) {
    ve.m(l, t);
    var u = fn;
    if (u && l) {
      var e = t && typeof t.as == "string" ? t.as : "script", a = 'link[rel="modulepreload"][as="' + ou(e) + '"][href="' + ou(l) + '"]', n = a;
      switch (e) {
        case "audioworklet":
        case "paintworklet":
        case "serviceworker":
        case "sharedworker":
        case "worker":
        case "script":
          n = on(l);
      }
      if (!hu.has(n) && (l = P({ rel: "modulepreload", href: l }, t), hu.set(n, l), u.querySelector(a) === null)) {
        switch (e) {
          case "audioworklet":
          case "paintworklet":
          case "serviceworker":
          case "sharedworker":
          case "worker":
          case "script":
            if (u.querySelector(ef(n)))
              return;
        }
        e = u.createElement("link"), Dt(e, "link", l), ct(e), u.head.appendChild(e);
      }
    }
  }
  function ty(l, t, u) {
    ve.S(l, t, u);
    var e = fn;
    if (e && l) {
      var a = Ee(e).hoistableStyles, n = cn(l);
      t = t || "default";
      var f = a.get(n);
      if (!f) {
        var c = { loading: 0, preload: null };
        if (f = e.querySelector(
          uf(n)
        ))
          c.loading = 5;
        else {
          l = P(
            { rel: "stylesheet", href: l, "data-precedence": t },
            u
          ), (u = hu.get(n)) && to(l, u);
          var v = f = e.createElement("link");
          ct(v), Dt(v, "link", l), v._p = new Promise(function(S, A) {
            v.onload = S, v.onerror = A;
          }), v.addEventListener("load", function() {
            c.loading |= 1;
          }), v.addEventListener("error", function() {
            c.loading |= 2;
          }), c.loading |= 4, Di(f, t, e);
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
    ve.X(l, t);
    var u = fn;
    if (u && l) {
      var e = Ee(u).hoistableScripts, a = on(l), n = e.get(a);
      n || (n = u.querySelector(ef(a)), n || (l = P({ src: l, async: !0 }, t), (t = hu.get(a)) && uo(l, t), n = u.createElement("script"), ct(n), Dt(n, "link", l), u.head.appendChild(n)), n = {
        type: "script",
        instance: n,
        count: 1,
        state: null
      }, e.set(a, n));
    }
  }
  function ey(l, t) {
    ve.M(l, t);
    var u = fn;
    if (u && l) {
      var e = Ee(u).hoistableScripts, a = on(l), n = e.get(a);
      n || (n = u.querySelector(ef(a)), n || (l = P({ src: l, async: !0, type: "module" }, t), (t = hu.get(a)) && uo(l, t), n = u.createElement("script"), ct(n), Dt(n, "link", l), u.head.appendChild(n)), n = {
        type: "script",
        instance: n,
        count: 1,
        state: null
      }, e.set(a, n));
    }
  }
  function u1(l, t, u, e) {
    var a = (a = Eu.current) ? tf(a) : null;
    if (!a) throw Error(o(446));
    switch (l) {
      case "meta":
      case "title":
        return null;
      case "style":
        return typeof u.precedence == "string" && typeof u.href == "string" ? (u = cn(u.href), t = Ee(
          a
        ).hoistableStyles, e = t.get(u), e || (e = {
          type: "style",
          instance: null,
          count: 0,
          state: null
        }, t.set(u, e)), e) : { type: "void", instance: null, count: 0, state: null };
      case "link":
        if (u.rel === "stylesheet" && typeof u.href == "string" && typeof u.precedence == "string") {
          l = cn(u.href);
          var n = Ee(
            a
          ).hoistableStyles, f = n.get(l);
          if (f || (a = a.ownerDocument || a, f = {
            type: "stylesheet",
            instance: null,
            count: 0,
            state: { loading: 0, preload: null }
          }, n.set(l, f), (n = a.querySelector(
            uf(l)
          )) ? n._p || (f.instance = n, f.state.loading = 5) : (n = hu.get(l), n || (n = {
            rel: "preload",
            as: "style",
            href: u.href,
            crossOrigin: u.crossOrigin,
            integrity: u.integrity,
            media: u.media,
            hrefLang: u.hrefLang,
            referrerPolicy: u.referrerPolicy
          }, hu.set(l, n)), ay(
            a,
            l,
            n,
            f.state
          ))), t && e === null)
            throw Error(o(528, ""));
          return f;
        }
        if (t && e !== null)
          throw Error(o(529, ""));
        return null;
      case "script":
        return t = u.async, u = u.src, typeof u == "string" && t && typeof t != "function" && typeof t != "symbol" ? (u = on(u), t = Ee(
          a
        ).hoistableScripts, e = t.get(u), e || (e = {
          type: "script",
          instance: null,
          count: 0,
          state: null
        }, t.set(u, e)), e) : { type: "void", instance: null, count: 0, state: null };
      default:
        throw Error(o(444, l));
    }
  }
  function cn(l) {
    return 'href="' + ou(l) + '"';
  }
  function uf(l) {
    return 'link[rel="stylesheet"][' + l + "]";
  }
  function e1(l) {
    return P({}, l, {
      "data-precedence": l.precedence,
      precedence: null
    });
  }
  function ay(l, t, u, e) {
    if (t = l.querySelector(
      'link[rel="preload"][as="style"][' + t + "]"
    )) {
      if (t[Au] !== !0) {
        e.loading = 1;
        return;
      }
    } else
      t = l.createElement("link"), t[Au] = !0, t.onload = t.onerror = gf.bind(null, t), Dt(t, "link", u), ct(t), l.head.appendChild(t);
    e.preload = t, t.addEventListener("load", function() {
      return e.loading |= 1;
    }), t.addEventListener("error", function() {
      return e.loading |= 2;
    });
  }
  function on(l) {
    return '[src="' + ou(l) + '"]';
  }
  function ef(l) {
    return "script[async]" + l;
  }
  function a1(l, t, u) {
    if (t.count++, t.instance === null)
      switch (t.type) {
        case "style":
          var e = l.querySelector(
            'style[data-href~="' + ou(u.href) + '"]'
          );
          if (e)
            return t.instance = e, ct(e), e;
          var a = P({}, u, {
            "data-href": u.href,
            "data-precedence": u.precedence,
            href: null,
            precedence: null
          });
          return e = (l.ownerDocument || l).createElement(
            "style"
          ), ct(e), Dt(e, "style", a), Di(e, u.precedence, l), t.instance = e;
        case "stylesheet":
          a = cn(u.href);
          var n = l.querySelector(
            uf(a)
          );
          if (n)
            return t.state.loading |= 4, t.instance = n, ct(n), n;
          e = e1(u), (a = hu.get(a)) && to(e, a), n = (l.ownerDocument || l).createElement("link"), ct(n);
          var f = n;
          return f._p = new Promise(function(c, v) {
            f.onload = c, f.onerror = v;
          }), Dt(n, "link", e), t.state.loading |= 4, Di(n, u.precedence, l), t.instance = n;
        case "script":
          return n = on(u.src), (a = l.querySelector(
            ef(n)
          )) ? (t.instance = a, ct(a), a) : (e = u, (a = hu.get(n)) && (e = P({}, u), uo(e, a)), l = l.ownerDocument || l, a = l.createElement("script"), ct(a), Dt(a, "link", e), l.head.appendChild(a), t.instance = a);
        case "void":
          return null;
        default:
          throw Error(o(443, t.type));
      }
    else
      t.type === "stylesheet" && (t.state.loading & 4) === 0 && (e = t.instance, t.state.loading |= 4, Di(e, u.precedence, l));
    return t.instance;
  }
  function Di(l, t, u) {
    for (var e = u.querySelectorAll(
      'link[rel="stylesheet"][data-precedence],style[data-precedence]'
    ), a = e.length ? e[e.length - 1] : null, n = a, f = 0; f < e.length; f++) {
      var c = e[f];
      if (c.dataset.precedence === t) n = c;
      else if (n !== a) break;
    }
    n ? n.parentNode.insertBefore(l, n.nextSibling) : (t = u.nodeType === 9 ? u.head : u, t.insertBefore(l, t.firstChild));
  }
  function to(l, t) {
    l.crossOrigin == null && (l.crossOrigin = t.crossOrigin), l.referrerPolicy == null && (l.referrerPolicy = t.referrerPolicy), l.title == null && (l.title = t.title);
  }
  function uo(l, t) {
    l.crossOrigin == null && (l.crossOrigin = t.crossOrigin), l.referrerPolicy == null && (l.referrerPolicy = t.referrerPolicy), l.integrity == null && (l.integrity = t.integrity);
  }
  var Ri = null;
  function n1(l, t, u) {
    if (Ri === null) {
      var e = /* @__PURE__ */ new Map(), a = Ri = /* @__PURE__ */ new Map();
      a.set(u, e);
    } else
      a = Ri, e = a.get(u), e || (e = /* @__PURE__ */ new Map(), a.set(u, e));
    if (e.has(l)) return e;
    for (e.set(l, null), u = u.getElementsByTagName(l), a = 0; a < u.length; a++) {
      var n = u[a];
      if (!(n[pu] || n[dl] || l === "link" && n.getAttribute("rel") === "stylesheet") && n.namespaceURI !== "http://www.w3.org/2000/svg") {
        var f = n.getAttribute(t) || "";
        f = l + f;
        var c = e.get(f);
        c ? c.push(n) : e.set(f, [n]);
      }
    }
    return e;
  }
  function eo(l, t, u) {
    l = l.ownerDocument || l, l.head.insertBefore(
      u,
      t === "title" ? l.querySelector("head > title") : null
    );
  }
  function ny(l, t, u) {
    if (u === 1 || t.itemProp != null) return !1;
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
    typeof t.decode == "function" && (l.imgCount++, t.complete || (l.imgBytes += c1(t), l.suspenseyImages.push(t)), l = cy.bind(l), t.decode().then(l, l));
  }
  function fy(l, t, u, e) {
    if (u.type === "stylesheet" && (typeof e.media != "string" || matchMedia(e.media).matches !== !1) && (u.state.loading & 4) === 0) {
      if (u.instance === null) {
        var a = cn(e.href), n = t.querySelector(
          uf(a)
        );
        if (n) {
          t = n._p, t !== null && typeof t == "object" && typeof t.then == "function" && (l.count++, l = af.bind(l), t.then(l, l)), u.state.loading |= 4, u.instance = n, ct(n);
          return;
        }
        n = t.ownerDocument || t, e = e1(e), (a = hu.get(a)) && to(e, a), n = n.createElement("link"), ct(n);
        var f = n;
        f._p = new Promise(function(c, v) {
          f.onload = c, f.onerror = v;
        }), Dt(n, "link", e), u.instance = n;
      }
      l.stylesheets === null && (l.stylesheets = /* @__PURE__ */ new Map()), l.stylesheets.set(u, t), (t = u.state.preload) && (u.state.loading & 3) === 0 && (l.count++, u = af.bind(l), t.addEventListener("load", u), t.addEventListener("error", u));
    }
  }
  var Ni = 0;
  function iy(l, t) {
    return l.stylesheets && l.count === 0 && Ui(l, l.stylesheets), 0 < l.count || 0 < l.imgCount ? function(u) {
      var e = setTimeout(function() {
        if (l.stylesheets && Ui(l, l.stylesheets), l.unsuspend) {
          var n = l.unsuspend;
          l.unsuspend = null, n();
        }
      }, 6e4 + t);
      0 < l.imgBytes && Ni === 0 && (Ni = 62500 * Od());
      var a = setTimeout(
        function() {
          if (l.waitingForImages = !1, l.count === 0 && (l.stylesheets && Ui(l, l.stylesheets), l.unsuspend)) {
            var n = l.unsuspend;
            l.unsuspend = null, n();
          }
        },
        (l.imgBytes > Ni ? 50 : 800) + t
      );
      return l.unsuspend = u, function() {
        l.unsuspend = null, clearTimeout(e), clearTimeout(a);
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
  function af() {
    this.count--, s1(this);
  }
  function cy() {
    this.imgCount--, s1(this);
  }
  var Ci = null;
  function Ui(l, t) {
    l.stylesheets = null, l.unsuspend !== null && (l.count++, Ci = /* @__PURE__ */ new Map(), t.forEach(oy, l), Ci = null, af.call(l));
  }
  function oy(l, t) {
    if (!(t.state.loading & 4)) {
      var u = Ci.get(l);
      if (u) var e = u.get(null);
      else {
        u = /* @__PURE__ */ new Map(), Ci.set(l, u);
        for (var a = l.querySelectorAll(
          "link[data-precedence],style[data-precedence]"
        ), n = 0; n < a.length; n++) {
          var f = a[n];
          (f.nodeName === "LINK" || f.getAttribute("media") !== "not all") && (u.set(f.dataset.precedence, f), e = f);
        }
        e && u.set(null, e);
      }
      a = t.instance, f = a.getAttribute("data-precedence"), n = u.get(f) || e, n === e && u.set(null, a), u.set(f, a), this.count++, e = af.bind(this), a.addEventListener("load", e), a.addEventListener("error", e), n ? n.parentNode.insertBefore(a, n.nextSibling) : (l = l.nodeType === 9 ? l.head : l, l.insertBefore(a, l.firstChild)), t.state.loading |= 4;
    }
  }
  var sn = {
    $$typeof: Kl,
    Provider: null,
    Consumer: null,
    _currentValue: $t,
    _currentValue2: $t,
    _threadCount: 0
  };
  function sy(l, t, u, e, a, n, f, c, v) {
    this.tag = 1, this.containerInfo = l, this.pingCache = this.current = this.pendingChildren = null, this.timeoutHandle = -1, this.callbackNode = this.next = this.pendingContext = this.context = this.cancelPendingCommit = null, this.callbackPriority = 0, this.expirationTimes = yt(-1), this.entangledLanes = this.shellSuspendCounter = this.errorRecoveryDisabledLanes = this.expiredLanes = this.warmLanes = this.pingedLanes = this.suspendedLanes = this.pendingLanes = 0, this.entanglements = yt(0), this.hiddenUpdates = yt(null), this.identifierPrefix = e, this.onUncaughtError = a, this.onCaughtError = n, this.onRecoverableError = f, this.pooledCache = null, this.pooledCacheLanes = 0, this.formState = v, this.transitionTypes = null, this.incompleteTransitions = /* @__PURE__ */ new Map();
  }
  function r1(l, t, u, e, a, n, f, c, v, S, A, z) {
    return l = new sy(
      l,
      t,
      u,
      f,
      v,
      S,
      A,
      z,
      c
    ), t = 1, n === !0 && (t |= 24), n = Zt(3, null, null, t), l.current = n, n.stateNode = l, t = Sc(), t.refCount++, l.pooledCache = t, t.refCount++, n.memoizedState = {
      element: e,
      isDehydrated: u,
      cache: t
    }, bc(n), l;
  }
  function v1(l) {
    return l ? (l = Ya, l) : Ya;
  }
  function m1(l, t, u, e, a, n) {
    a = v1(a), e.context === null ? e.context = a : e.pendingContext = a, e = Re(t), e.payload = { element: u }, n = n === void 0 ? null : n, n !== null && (e.callback = n), u = Ne(l, e, t), u !== null && (wt(u, l, t), Yn(u, l, t));
  }
  function d1(l, t) {
    if (l = l.memoizedState, l !== null && l.dehydrated !== null) {
      var u = l.retryLane;
      l.retryLane = u !== 0 && u < t ? u : t;
    }
  }
  function ao(l, t) {
    d1(l, t), (l = l.alternate) && d1(l, t);
  }
  function y1(l) {
    if (l.tag === 13 || l.tag === 31) {
      var t = ua(l, 67108864);
      t !== null && wt(t, l, 67108864), ao(l, 67108864);
    }
  }
  function g1(l) {
    if (l.tag === 13 || l.tag === 31) {
      var t = au();
      t = Wl(t);
      var u = ua(l, t);
      u !== null && wt(u, l, t), ao(l, t);
    }
  }
  var rn = !0;
  function ry(l, t, u, e) {
    var a = B.T;
    B.T = null;
    var n = J.p;
    try {
      J.p = 2, no(l, t, u, e);
    } finally {
      J.p = n, B.T = a;
    }
  }
  function vy(l, t, u, e) {
    var a = B.T;
    B.T = null;
    var n = J.p;
    try {
      J.p = 8, no(l, t, u, e);
    } finally {
      J.p = n, B.T = a;
    }
  }
  function no(l, t, u, e) {
    if (rn) {
      var a = fo(e);
      if (a === null)
        j0(
          l,
          t,
          e,
          Hi,
          u
        ), S1(l, e);
      else if (dy(
        a,
        l,
        t,
        u,
        e
      ))
        e.stopPropagation();
      else if (S1(l, e), t & 4 && -1 < my.indexOf(l)) {
        for (; a !== null; ) {
          var n = Se(a);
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
                    Ku(n), (Tl & 6) === 0 && (hi = Ct() + 500, In(0));
                  }
                }
                break;
              case 31:
              case 13:
                c = ua(n, 2), c !== null && wt(c, n, 2), Ti(), ao(n, 2);
            }
          if (n = fo(e), n === null && j0(
            l,
            t,
            e,
            Hi,
            u
          ), n === a) break;
          a = n;
        }
        a !== null && e.stopPropagation();
      } else
        j0(
          l,
          t,
          e,
          null,
          u
        );
    }
  }
  function fo(l) {
    return l = Ki(l), io(l);
  }
  var Hi = null;
  function io(l) {
    if (Hi = null, l = Iu(l), l !== null) {
      var t = M(l);
      if (t === null) l = null;
      else {
        var u = t.tag;
        if (u === 13) {
          if (l = V(t), l !== null) return l;
          l = null;
        } else if (u === 31) {
          if (l = W(t), l !== null) return l;
          l = null;
        } else if (u === 3) {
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
        switch (ye()) {
          case $e:
            return 2;
          case za:
            return 8;
          case ge:
          case df:
            return 32;
          case hn:
            return 268435456;
          default:
            return 32;
        }
      default:
        return 32;
    }
  }
  var co = !1, Le = null, Qe = null, Ve = null, nf = /* @__PURE__ */ new Map(), ff = /* @__PURE__ */ new Map(), Ze = [], my = "mousedown mouseup touchcancel touchend touchstart auxclick dblclick pointercancel pointerdown pointerup dragend dragstart drop compositionend compositionstart keydown keypress keyup input textInput copy cut paste click change contextmenu reset".split(
    " "
  );
  function S1(l, t) {
    switch (l) {
      case "focusin":
      case "focusout":
        Le = null;
        break;
      case "dragenter":
      case "dragleave":
        Qe = null;
        break;
      case "mouseover":
      case "mouseout":
        Ve = null;
        break;
      case "pointerover":
      case "pointerout":
        nf.delete(t.pointerId);
        break;
      case "gotpointercapture":
      case "lostpointercapture":
        ff.delete(t.pointerId);
    }
  }
  function cf(l, t, u, e, a, n) {
    return l === null || l.nativeEvent !== n ? (l = {
      blockedOn: t,
      domEventName: u,
      eventSystemFlags: e,
      nativeEvent: n,
      targetContainers: [a]
    }, t !== null && (t = Se(t), t !== null && y1(t)), l) : (l.eventSystemFlags |= e, t = l.targetContainers, a !== null && t.indexOf(a) === -1 && t.push(a), l);
  }
  function dy(l, t, u, e, a) {
    switch (t) {
      case "focusin":
        return Le = cf(
          Le,
          l,
          t,
          u,
          e,
          a
        ), !0;
      case "dragenter":
        return Qe = cf(
          Qe,
          l,
          t,
          u,
          e,
          a
        ), !0;
      case "mouseover":
        return Ve = cf(
          Ve,
          l,
          t,
          u,
          e,
          a
        ), !0;
      case "pointerover":
        var n = a.pointerId;
        return nf.set(
          n,
          cf(
            nf.get(n) || null,
            l,
            t,
            u,
            e,
            a
          )
        ), !0;
      case "gotpointercapture":
        return n = a.pointerId, ff.set(
          n,
          cf(
            ff.get(n) || null,
            l,
            t,
            u,
            e,
            a
          )
        ), !0;
    }
    return !1;
  }
  function E1(l) {
    var t = Iu(l.target);
    if (t !== null) {
      var u = M(t);
      if (u !== null) {
        if (t = u.tag, t === 13) {
          if (t = V(u), t !== null) {
            l.blockedOn = t, Vt(l.priority, function() {
              g1(u);
            });
            return;
          }
        } else if (t === 31) {
          if (t = W(u), t !== null) {
            l.blockedOn = t, Vt(l.priority, function() {
              g1(u);
            });
            return;
          }
        } else if (t === 3 && u.stateNode.current.memoizedState.isDehydrated) {
          l.blockedOn = u.tag === 3 ? u.stateNode.containerInfo : null;
          return;
        }
      }
    }
    l.blockedOn = null;
  }
  function Bi(l) {
    if (l.blockedOn !== null) return !1;
    for (var t = l.targetContainers; 0 < t.length; ) {
      var u = fo(l.nativeEvent);
      if (u === null) {
        u = l.nativeEvent;
        var e = new u.constructor(
          u.type,
          u
        );
        Zi = e, u.target.dispatchEvent(e), Zi = null;
      } else
        return t = Se(u), t !== null && y1(t), l.blockedOn = u, !1;
      t.shift();
    }
    return !0;
  }
  function T1(l, t, u) {
    Bi(l) && u.delete(t);
  }
  function yy() {
    co = !1, Le !== null && Bi(Le) && (Le = null), Qe !== null && Bi(Qe) && (Qe = null), Ve !== null && Bi(Ve) && (Ve = null), nf.forEach(T1), ff.forEach(T1);
  }
  function pi(l, t) {
    l.blockedOn === t && (l.blockedOn = null, co || (co = !0, i.unstable_scheduleCallback(
      i.unstable_NormalPriority,
      yy
    )));
  }
  var Yi = null;
  function A1(l) {
    Yi !== l && (Yi = l, i.unstable_scheduleCallback(
      i.unstable_NormalPriority,
      function() {
        Yi === l && (Yi = null);
        for (var t = 0; t < l.length; t += 3) {
          var u = l[t], e = l[t + 1], a = l[t + 2];
          if (typeof e != "function") {
            if (io(e || u) === null)
              continue;
            break;
          }
          var n = Se(u);
          n !== null && (l.splice(t, 3), t -= 3, Vc(
            n,
            {
              pending: !0,
              data: a,
              method: u.method,
              action: e
            },
            e,
            a
          ));
        }
      }
    ));
  }
  function vn(l) {
    function t(v) {
      return pi(v, l);
    }
    Le !== null && pi(Le, l), Qe !== null && pi(Qe, l), Ve !== null && pi(Ve, l), nf.forEach(t), ff.forEach(t);
    for (var u = 0; u < Ze.length; u++) {
      var e = Ze[u];
      e.blockedOn === l && (e.blockedOn = null);
    }
    for (; 0 < Ze.length && (u = Ze[0], u.blockedOn === null); )
      E1(u), u.blockedOn === null && Ze.shift();
    if (u = (l.ownerDocument || l).$$reactFormReplay, u != null)
      for (e = 0; e < u.length; e += 3) {
        var a = u[e], n = u[e + 1], f = a[El] || null;
        if (typeof n == "function")
          f || A1(u);
        else if (f) {
          var c = null;
          if (n && n.hasAttribute("formAction")) {
            if (a = n, f = n[El] || null)
              c = f.formAction;
            else if (io(a) !== null) continue;
          } else c = f.action;
          typeof c == "function" ? u[e + 1] = c : (u.splice(e, 3), e -= 3), A1(u);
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
      a !== null && (a(), a = null), e || setTimeout(u, 20);
    }
    function u() {
      if (!e && !navigation.transition) {
        var n = navigation.currentEntry;
        n && n.url != null && navigation.navigate(n.url, {
          state: n.getState(),
          info: "react-transition",
          history: "replace"
        });
      }
    }
    if (typeof navigation == "object") {
      var e = !1, a = null;
      return navigation.addEventListener("navigate", l), navigation.addEventListener("navigatesuccess", t), navigation.addEventListener("navigateerror", t), setTimeout(u, 100), function() {
        e = !0, navigation.removeEventListener("navigate", l), navigation.removeEventListener("navigatesuccess", t), navigation.removeEventListener("navigateerror", t), a !== null && (a(), a = null);
      };
    }
  }
  function oo(l) {
    this._internalRoot = l;
  }
  xi.prototype.render = oo.prototype.render = function(l) {
    var t = this._internalRoot;
    if (t === null) throw Error(o(409));
    var u = t.current, e = au();
    m1(u, e, l, t, null, null);
  }, xi.prototype.unmount = oo.prototype.unmount = function() {
    var l = this._internalRoot;
    if (l !== null) {
      this._internalRoot = null;
      var t = l.containerInfo;
      m1(l.current, 2, null, l, null, null), Ti(), t[ut] = null;
    }
  };
  function xi(l) {
    this._internalRoot = l;
  }
  xi.prototype.unstable_scheduleHydration = function(l) {
    if (l) {
      var t = iu();
      l = { blockedOn: null, target: l, priority: t };
      for (var u = 0; u < Ze.length && t !== 0 && t < Ze[u].priority; u++) ;
      Ze.splice(u, 0, l), u === 0 && E1(l);
    }
  };
  var _1 = r.version;
  if (_1 !== "19.3.1")
    throw Error(
      o(
        527,
        _1,
        "19.3.1"
      )
    );
  J.findDOMNode = function(l) {
    var t = l._reactInternals;
    if (t === void 0)
      throw typeof l.render == "function" ? Error(o(188)) : (l = Object.keys(l).join(","), Error(o(268, l)));
    return l = m(t), l = l !== null ? U(l) : null, l = l === null ? null : l.stateNode, l;
  };
  var gy = {
    bundleType: 0,
    version: "19.3.1",
    rendererPackageName: "react-dom",
    currentDispatcherRef: B,
    reconcilerVersion: "19.3.1"
  };
  if (typeof __REACT_DEVTOOLS_GLOBAL_HOOK__ < "u") {
    var qi = __REACT_DEVTOOLS_GLOBAL_HOOK__;
    if (!qi.isDisabled && qi.supportsFiber)
      try {
        Y = qi.inject(
          gy
        ), G = qi;
      } catch {
      }
  }
  return sf.createRoot = function(l, t) {
    if (!O(l)) throw Error(o(299));
    var u = !1, e = "", a = vr, n = mr, f = dr;
    return t != null && (t.unstable_strictMode === !0 && (u = !0), t.identifierPrefix !== void 0 && (e = t.identifierPrefix), t.onUncaughtError !== void 0 && (a = t.onUncaughtError), t.onCaughtError !== void 0 && (n = t.onCaughtError), t.onRecoverableError !== void 0 && (f = t.onRecoverableError)), t = r1(
      l,
      1,
      !1,
      null,
      null,
      u,
      e,
      null,
      a,
      n,
      f,
      b1
    ), l[ut] = t.current, G0(l), new oo(t);
  }, sf.hydrateRoot = function(l, t, u) {
    if (!O(l)) throw Error(o(299));
    var e = !1, a = "", n = vr, f = mr, c = dr, v = null;
    return u != null && (u.unstable_strictMode === !0 && (e = !0), u.identifierPrefix !== void 0 && (a = u.identifierPrefix), u.onUncaughtError !== void 0 && (n = u.onUncaughtError), u.onCaughtError !== void 0 && (f = u.onCaughtError), u.onRecoverableError !== void 0 && (c = u.onRecoverableError), u.formState !== void 0 && (v = u.formState)), t = r1(
      l,
      1,
      !0,
      t,
      u ?? null,
      e,
      a,
      v,
      n,
      f,
      c,
      b1
    ), t.context = v1(null), u = t.current, e = au(), e = Wl(e), a = Re(e), a.callback = null, Ne(u, a, e), u = e, t.current.lanes = u, gt(t, u), Ku(t), l[ut] = t.current, G0(l), new xi(t);
  }, sf.version = "19.3.1", sf;
}
var B1;
function My() {
  if (B1) return vo.exports;
  B1 = 1;
  function i() {
    if (!(typeof __REACT_DEVTOOLS_GLOBAL_HOOK__ > "u" || typeof __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE != "function"))
      try {
        __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE(i);
      } catch (r) {
        console.error(r);
      }
  }
  return i(), vo.exports = Oy(), vo.exports;
}
var Dy = My();
const Ry = [{ src: "https://images.unsplash.com/photo-1619896849560-f92c4330f1a6?auto=format&fit=crop&w=1200&q=80", alt: "A woman backlit by a low sun" }, { src: "https://images.unsplash.com/photo-1596999380413-92d171935be8?auto=format&fit=crop&w=1200&q=80", alt: "An orange umbrella on a beach under a clear sky" }, { src: "https://images.unsplash.com/photo-1760445529402-3accb85b4dfc?auto=format&fit=crop&w=1200&q=80", alt: "Wooden shelves striped with evening sun" }, { src: "https://images.unsplash.com/photo-1643804158865-df09560b2bcc?auto=format&fit=crop&w=1200&q=80", alt: "A film camera on a wooden table" }, { src: "https://images.unsplash.com/photo-1637051611188-115e3add7d5a?auto=format&fit=crop&w=1200&q=80", alt: "A bay at dusk washed with an orange light leak" }, { src: "https://images.unsplash.com/photo-1716015110555-4e4e3105bc6d?auto=format&fit=crop&w=1200&q=80", alt: "Late sun and a shadow above a vase of roses" }], Gi = {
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
}, p1 = { into: {}, out: { hover: "advanced" } }, Ny = { advanced: Gi };
function Cy(i) {
  var s, o;
  const r = { ...i };
  for (const [O, M] of Object.entries(p1.into)) r[O] = ((s = i == null ? void 0 : i[M]) == null ? void 0 : s[O]) ?? ((o = Ny[M]) == null ? void 0 : o[O]);
  for (const [O, M] of Object.entries(p1.out))
    r[O] !== void 0 && (r[M] = { ...r[M] ?? {}, [O]: r[O] });
  return r;
}
const mn = Math.PI / 180, jt = 2048, Uy = Math.PI * (3 - Math.sqrt(5)), Hy = `url("data:image/svg+xml;utf8,${encodeURIComponent(
  "<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 1.4 -0.2'/></filter><rect width='100%' height='100%' filter='url(#n)'/></svg>"
)}")`;
function Y1(i) {
  const r = String(i || "").trim();
  if (r[0] === "#") {
    let o = r.slice(1);
    (o.length === 3 || o.length === 4) && (o = o.split("").map((M) => M + M).join(""));
    const O = parseInt(o.slice(0, 6), 16);
    return [O >> 16 & 255, O >> 8 & 255, O & 255];
  }
  const s = r.match(/rgba?\(([^)]+)\)/);
  if (s) {
    const o = s[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat);
    return [o[0] || 0, o[1] || 0, o[2] || 0];
  }
  return [168, 168, 169];
}
function By(i, r, s) {
  const o = Y1(i), O = Y1(r);
  return `rgb(${Math.round(o[0] + (O[0] - o[0]) * s)},${Math.round(o[1] + (O[1] - o[1]) * s)},${Math.round(o[2] + (O[2] - o[2]) * s)})`;
}
function py(i) {
  let r = i >>> 0 || 1;
  return () => {
    r = r + 1831565813 >>> 0;
    let s = r;
    return s = Math.imul(s ^ s >>> 15, s | 1), s ^= s + Math.imul(s ^ s >>> 7, s | 61), ((s ^ s >>> 14) >>> 0) / 4294967296;
  };
}
const ho = (i, r, s) => Math.min(s, Math.max(r, i));
function mt(i, r, s, o, O, M) {
  const V = i.createLinearGradient(r, s, o, O);
  for (const [W, L] of M) V.addColorStop(W, L);
  return V;
}
function So(i, r, s, o, O, M) {
  const V = i.createRadialGradient(r, s, o, r, s, O);
  for (const [W, L] of M) V.addColorStop(W, L);
  return V;
}
function Ju(i, r, s, o, O, M) {
  M = Math.min(M, o / 2, O / 2), i.beginPath(), i.moveTo(r + M, s), i.arcTo(r + o, s, r + o, s + O, M), i.arcTo(r + o, s + O, r, s + O, M), i.arcTo(r, s + O, r, s, M), i.arcTo(r, s, r + o, s, M), i.closePath();
}
function Rl(i, r, s, o, O, M = 0) {
  i.beginPath(), i.ellipse(r, s, Math.max(0.1, o), Math.max(0.1, O), M, 0, Math.PI * 2);
}
function Je(i, r, s, o, O) {
  i.fillStyle = "rgba(0,0,0,0.10)", Rl(i, r, s, o, O), i.fill();
}
const Xi = (i, r, s) => mt(i, r, 0, s, 0, [[0, "#B9B9B9"], [0.45, "#FAFAFA"], [1, "#A9A9A9"]]), x1 = [
  { a: 0.8, g: "#F4F4F3", d: (i, r, s) => {
    const o = r * 0.44, O = (r - o) / 2, M = s * 0.2, V = s * 0.48;
    Je(i, r / 2, M + V + s * 0.1, o * 0.62, s * 0.025), i.fillStyle = mt(i, O, 0, O + o, 0, [[0, "#DCDCDA"], [0.35, "#FFFFFF"], [1, "#D2D2D0"]]), Ju(i, O, M, o, V, o * 0.28), i.fill(), i.fillStyle = mt(i, O, 0, O + o, 0, [[0, "#BDB8B2"], [0.4, "#E3DFDA"], [1, "#B5AFA6"]]), Ju(i, O + o * 0.02, M + V - 2, o * 0.96, s * 0.09, 4), i.fill();
  } },
  { a: 0.9, g: "#DCDAD9", d: (i, r, s) => {
    const o = r * 0.36, O = s * 0.58, M = (r - o) / 2, V = s * 0.18;
    Je(i, r / 2, V + O + s * 0.04, o * 0.6, s * 0.03), i.fillStyle = mt(i, M, V, M + o, V + O, [[0, "#F2C0AE"], [0.5, "#D0907C"], [1, "#A9604F"]]), Ju(i, M, V, o, O, o / 2), i.fill(), i.strokeStyle = "#8C4E40", i.lineWidth = r * 0.014, Rl(i, r / 2, V + O * 0.32, o * 0.22, o * 0.22), i.stroke(), i.fillStyle = "#7A4034", Rl(i, r / 2, V + O * 0.32, o * 0.07, o * 0.07), i.fill();
  } },
  { a: 0.78, g: "#978C84", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, 0, r, s, [[0, "#B0A69D"], [1, "#847970"]]), i.fillRect(0, 0, r, s);
    let o = r * 0.28;
    i.fillStyle = Xi(i, o - r * 0.05, o + r * 0.05), Ju(i, o - r * 0.045, s * 0.12, r * 0.09, s * 0.36, r * 0.04), i.fill(), Ju(i, o - r * 0.03, s * 0.46, r * 0.06, s * 0.42, r * 0.03), i.fill(), o = r * 0.5, i.fillStyle = Xi(i, o - r * 0.06, o + r * 0.06);
    for (let O = 0; O < 4; O++) i.fillRect(o - r * 0.05 + O * r * 0.028, s * 0.12, r * 0.016, s * 0.16);
    Ju(i, o - r * 0.055, s * 0.26, r * 0.11, s * 0.08, r * 0.03), i.fill(), Ju(i, o - r * 0.025, s * 0.32, r * 0.05, s * 0.56, r * 0.025), i.fill(), o = r * 0.72, i.fillStyle = Xi(i, o - r * 0.09, o + r * 0.09), Rl(i, o, s * 0.24, r * 0.085, s * 0.12), i.fill(), Ju(i, o - r * 0.022, s * 0.34, r * 0.044, s * 0.54, r * 0.022), i.fill();
  } },
  { a: 0.85, g: "#F7F7F6", d: (i, r, s) => {
    const o = r * 0.36, O = r / 2, M = s * 0.42;
    i.fillStyle = mt(i, 0, s * 0.78, 0, s * 0.95, [[0, "#B08A5A"], [1, "#7A5A34"]]), i.fillRect(r * 0.3, s * 0.8, r * 0.4, s * 0.12), i.fillStyle = So(i, O, M, o * 0.1, o, [[0, "#FFD58A"], [0.5, "#F0AE52"], [0.85, "#E3A34F"], [1, "#C47A2C"]]), Rl(i, O, M, o, o), i.fill(), i.fillStyle = mt(i, O - o, M - o, O + o, M + o, [[0, "rgba(255,255,255,0)"], [0.45, "rgba(255,240,200,0.45)"], [0.55, "rgba(255,255,255,0)"]]), Rl(i, O, M, o, o), i.fill(), i.strokeStyle = "rgba(160,90,20,0.25)", i.lineWidth = r * 6e-3, Rl(i, O, M, o * 0.5, o * 0.5), i.stroke(), Rl(i, O, M, o * 0.72, o * 0.72), i.stroke(), i.fillStyle = "#F2C27A", Rl(i, O, M, o * 0.24, o * 0.24), i.fill(), i.fillStyle = "#F7F7F6", Rl(i, O, M, o * 0.09, o * 0.09), i.fill();
  } },
  { a: 0.8, g: "#FAFAFA", d: (i, r, s) => {
    Je(i, r * 0.5, s * 0.88, r * 0.3, s * 0.03), i.save(), i.translate(r * 0.5, s * 0.5), i.rotate(-0.1);
    const o = r * 0.66, O = s * 0.68;
    i.fillStyle = "#E3A34F", i.fillRect(-o / 2, -O / 2, o, O), i.fillStyle = "#CF8A36", i.fillRect(-o / 2, -O / 2, o, O * 0.07), i.fillStyle = "#FAFAFA";
    for (let M = 0; M < 3; M++) for (let V = 0; V < 5; V++)
      Rl(i, -o * 0.32 + V * o * 0.16, -O * 0.28 + M * O * 0.12, o * 0.025, o * 0.025), i.fill();
    i.fillStyle = "#C47E30";
    for (let M = 0; M < 4; M++) i.fillRect(-o * 0.36, O * 0.08 + M * O * 0.08, o * (0.5 - M * 0.08), O * 0.02);
    i.restore();
  } },
  { a: 0.85, g: "#6E6E6E", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, 0, 0, s, [[0, "#8C8C8C"], [1, "#4A4A4A"]]), i.fillRect(0, 0, r, s);
    const o = r * 0.3, O = r * 0.4, M = s * 0.3, V = s * 0.76;
    i.fillStyle = "rgba(0,0,0,0.25)", Rl(i, r / 2, V + s * 0.03, O * 0.6, s * 0.04), i.fill(), i.fillStyle = mt(i, o, 0, o + O, 0, [[0, "#8A8A8A"], [0.3, "#F4F4F4"], [0.55, "#A4A4A4"], [0.8, "#E2E2E2"], [1, "#7A7A7A"]]), i.fillRect(o, M, O, V - M), Rl(i, r / 2, V, O / 2, s * 0.05), i.fill(), i.beginPath();
    for (let W = 0; W < 10; W++) {
      const L = o + O * W / 10;
      i.moveTo(L, M), i.lineTo(L + O / 20, M - s * 0.045), i.lineTo(L + O / 10, M);
    }
    i.fillStyle = "#D0D0D0", i.fill(), i.fillStyle = "#2B2B2B", Rl(i, r / 2, M, O / 2, s * 0.05), i.fill(), i.strokeStyle = "#DCDCDC", i.lineWidth = r * 0.01, i.stroke();
  } },
  { a: 1.45, g: "#F4F4F3", d: (i, r, s) => {
    i.strokeStyle = "#241F1F", i.lineWidth = s * 0.07, i.lineCap = "round", i.beginPath(), i.arc(r * 0.5, s * 0.72, r * 0.27, Math.PI * 1.08, Math.PI * 1.92), i.stroke(), i.fillStyle = "#050304", Rl(i, r * 0.25, s * 0.66, r * 0.07, s * 0.16, -0.35), i.fill(), Rl(i, r * 0.75, s * 0.66, r * 0.07, s * 0.16, 0.35), i.fill(), i.fillStyle = "#5A5450", Rl(i, r * 0.26, s * 0.62, r * 0.025, s * 0.05, -0.35), i.fill();
  } },
  { a: 0.72, g: "#CFCAC4", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, 0, 0, s, [[0, "#DCD7D1"], [0.72, "#BDB6AE"], [0.72, "#9E968D"], [1, "#8A8279"]]), i.fillRect(0, 0, r, s), i.fillStyle = "#625A56", i.fillRect(r * 0.08, s * 0.12, r * 0.1, s * 0.62), i.fillStyle = "#8A817C";
    for (let o = 0; o < 4; o++) i.fillRect(r * 0.08, s * (0.2 + o * 0.14), r * 0.1, s * 0.015);
    i.fillStyle = "#D9C6A8", i.fillRect(r * 0.42, s * 0.28, r * 0.32, s * 0.26), i.fillStyle = "#C9B391", i.fillRect(r * 0.38, s * 0.54, r * 0.4, s * 0.06), i.fillStyle = "#8E7A5E", i.fillRect(r * 0.4, s * 0.6, r * 0.03, s * 0.18), i.fillRect(r * 0.73, s * 0.6, r * 0.03, s * 0.18);
  } },
  { a: 0.85, g: "#F2F0EC", d: (i, r, s) => {
    const o = ["#22B8D8", "#E0408A", "#F2D02A", "#6CC04A", "#F07A2A", "#7A4CE0"];
    [[0.35, 0.35, 0.2], [0.62, 0.3, 0.16], [0.5, 0.58, 0.22], [0.28, 0.7, 0.14], [0.72, 0.66, 0.15], [0.55, 0.84, 0.1]].forEach(([M, V, W], L) => {
      i.fillStyle = o[L], Rl(i, r * M, s * V, r * W, r * W * 0.9), i.fill();
    }), i.fillStyle = "#1A1A1A", Rl(i, r * 0.5, s * 0.5, r * 0.03, r * 0.03), i.fill();
  } },
  { a: 1.2, g: "#2A1E18", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, 0, 0, s, [[0, "#3A2A20"], [1, "#1A120E"]]), i.fillRect(0, 0, r, s), i.fillStyle = mt(i, 0, s * 0.12, 0, s * 0.7, [[0, "#FFD58A"], [1, "#E8782A"]]), i.fillRect(r * 0.3, s * 0.12, r * 0.55, s * 0.58), i.fillStyle = "#1E140F", i.fillRect(r * 0.56, s * 0.12, r * 0.025, s * 0.58), i.fillRect(r * 0.3, s * 0.4, r * 0.55, s * 0.02), i.fillStyle = So(i, r * 0.58, s * 0.85, 0, r * 0.4, [[0, "rgba(240,150,60,0.6)"], [1, "rgba(240,150,60,0)"]]), i.fillRect(0, s * 0.7, r, s * 0.3);
  } },
  { a: 1.5, g: "#F4F4F3", d: (i, r, s) => {
    const o = [0.24, 0.5, 0.76], O = [0.42, 0.34, 0.38], M = [["#EADBC2", "#C7B08C"], ["#E8D6BC", "#BFA682"], ["#E9B9A4", "#B87A64"]];
    o.forEach((V, W) => {
      const L = r * V, m = r * 0.1, U = s * (0.8 - O[W]);
      Je(i, L, s * 0.8, m * 1.1, s * 0.03), i.fillStyle = mt(i, L - m, 0, L + m, 0, [[0, M[W][1]], [0.4, M[W][0]], [1, M[W][1]]]), i.fillRect(L - m, U, m * 2, s * 0.8 - U), Rl(i, L, s * 0.8, m, s * 0.035), i.fill(), i.fillStyle = M[W][0], Rl(i, L, U, m, s * 0.035), i.fill();
    });
  } },
  { a: 0.72, g: "#EDEDEC", d: (i, r, s) => {
    const o = r / 2;
    Je(i, o, s * 0.87, r * 0.22, s * 0.03), i.beginPath(), i.moveTo(o - r * 0.08, s * 0.18), i.lineTo(o + r * 0.08, s * 0.18), i.bezierCurveTo(o + r * 0.08, s * 0.32, o + r * 0.3, s * 0.42, o + r * 0.24, s * 0.66), i.bezierCurveTo(o + r * 0.2, s * 0.8, o + r * 0.14, s * 0.86, o, s * 0.86), i.bezierCurveTo(o - r * 0.14, s * 0.86, o - r * 0.2, s * 0.8, o - r * 0.24, s * 0.66), i.bezierCurveTo(o - r * 0.3, s * 0.42, o - r * 0.08, s * 0.32, o - r * 0.08, s * 0.18), i.closePath(), i.fillStyle = mt(i, o - r * 0.3, 0, o + r * 0.3, 0, [[0, "#D4D4D2"], [0.4, "#FFFFFF"], [1, "#C8C8C6"]]), i.fill();
  } },
  { a: 1.15, g: "#EFE9E2", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, s * 0.2, r, s, [[0, "#D98C72"], [1, "#A6563F"]]), i.beginPath(), i.moveTo(0, s), i.lineTo(0, s * 0.38), i.quadraticCurveTo(r * 0.5, s * 0.02, r, s * 0.34), i.lineTo(r, s), i.closePath(), i.fill(), i.fillStyle = "rgba(255,220,200,0.35)", i.beginPath(), i.moveTo(0, s * 0.38), i.quadraticCurveTo(r * 0.5, s * 0.02, r, s * 0.34), i.lineTo(r, s * 0.42), i.quadraticCurveTo(r * 0.5, s * 0.12, 0, s * 0.46), i.closePath(), i.fill();
  } },
  { a: 0.55, g: "#E6E6E6", d: (i, r, s) => {
    i.fillStyle = "#0E0E0E", i.fillRect(r * 0.14, s * 0.06, r * 0.72, s * 0.88), i.fillStyle = "#F2F2F2", Rl(i, r * 0.5, s * 0.3, r * 0.14, s * 0.08), i.fill(), Rl(i, r * 0.5, s * 0.6, r * 0.14, s * 0.1), i.fill(), i.fillStyle = "#9A9A9A", i.fillRect(r * 0.47, s * 0.38, r * 0.06, s * 0.12);
  } },
  { a: 1.1, g: "#F6F6F5", d: (i, r, s) => {
    Je(i, r * 0.5, s * 0.8, r * 0.3, s * 0.05), i.fillStyle = So(i, r * 0.46, s * 0.44, 0, r * 0.38, [[0, "#FFFFFF"], [0.55, "#C4C4C4"], [0.85, "#ECECEC"], [1, "#A8A8A8"]]), Rl(i, r * 0.5, s * 0.5, r * 0.36, s * 0.3, -0.2), i.fill(), i.fillStyle = "#8A8A8A", Rl(i, r * 0.5, s * 0.5, r * 0.06, s * 0.05, -0.2), i.fill();
  } },
  { a: 1, g: "#FBFBFB", d: (i, r, s) => {
    Je(i, r * 0.54, s * 0.82, r * 0.3, s * 0.04), i.fillStyle = "#0A0A0A", i.beginPath(), i.moveTo(r * 0.3, s * 0.2), i.lineTo(r * 0.42, s * 0.2), i.lineTo(r * 0.46, s * 0.55), i.lineTo(r * 0.74, s * 0.55), i.lineTo(r * 0.74, s * 0.8), i.lineTo(r * 0.68, s * 0.8), i.lineTo(r * 0.68, s * 0.64), i.lineTo(r * 0.42, s * 0.64), i.lineTo(r * 0.4, s * 0.8), i.lineTo(r * 0.34, s * 0.8), i.closePath(), i.fill();
  } },
  { a: 1.3, g: "#EEEEED", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, s * 0.42, 0, s * 0.48, [[0, "#C9C9C9"], [1, "#8E8E8E"]]), i.fillRect(r * 0.12, s * 0.42, r * 0.76, s * 0.06), i.fillStyle = Xi(i, r * 0.42, r * 0.58), Ju(i, r * 0.43, s * 0.48, r * 0.14, s * 0.22, r * 0.03), i.fill(), Je(i, r * 0.5, s * 0.74, r * 0.2, s * 0.03);
  } },
  { a: 1.45, g: "#C4C4C4", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, 0, 0, s, [[0, "#D0D0D0"], [1, "#A8A8A8"]]), i.fillRect(0, 0, r, s), i.fillStyle = "#7A7A7A", i.fillRect(r * 0.06, s * 0.15, r * 0.38, s * 0.7), i.fillStyle = "#E8E8E8", i.fillRect(r * 0.1, s * 0.2, r * 0.14, s * 0.3), i.fillStyle = "#3A3A3A", i.fillRect(r * 0.28, s * 0.55, r * 0.12, s * 0.25), i.fillStyle = mt(i, r * 0.55, 0, r * 0.95, 0, [[0, "#BDBDBD"], [0.5, "#F4F4F4"], [1, "#A0A0A0"]]), i.fillRect(r * 0.58, s * 0.35, r * 0.3, s * 0.3), i.fillStyle = "#E6E6E6", Rl(i, r * 0.88, s * 0.5, r * 0.06, s * 0.15), i.fill(), i.strokeStyle = "#8A8A8A", i.lineWidth = r * 8e-3;
    for (let o = 1; o < 5; o++)
      i.beginPath(), i.moveTo(r * (0.58 + o * 0.06), s * 0.35), i.lineTo(r * (0.58 + o * 0.06), s * 0.65), i.stroke();
  } },
  { a: 0.85, g: "#F7F7F6", d: (i, r, s) => {
    for (const o of [0, 1])
      i.save(), i.translate(r * (0.4 + 0.2 * o), s * 0.5), i.rotate(o ? 0.06 : -0.06), i.fillStyle = mt(i, -r * 0.03, 0, r * 0.03, 0, [[0, "#C8B48E"], [0.5, "#E8D8B8"], [1, "#BCA27A"]]), i.fillRect(-r * 0.03, -s * 0.36, r * 0.06, s * 0.6), i.fillStyle = "#3A3A3A", i.fillRect(-r * 0.03, s * 0.24, r * 0.06, s * 0.12), i.restore();
  } },
  { a: 0.6, g: "#6A6A6A", d: (i, r, s) => {
    i.fillStyle = mt(i, 0, 0, 0, s, [[0, "#7A7A7A"], [1, "#4E4E4E"]]), i.fillRect(0, 0, r, s), i.fillStyle = "#111111", Rl(i, r * 0.5, s * 0.3, r * 0.16, r * 0.16), i.fill(), Ju(i, r * 0.36, s * 0.42, r * 0.28, s * 0.4, r * 0.06), i.fill(), i.fillStyle = "rgba(255,255,255,0.7)", Rl(i, r * 0.45, s * 0.27, r * 0.04, r * 0.06), i.fill();
  } }
], Yy = [[0, "#CFCAC4"], [2, "#B5AFA6"], [3, "#FFFFFF"], [11, "#DCDAD9"], [4, "#F0EEEA"]];
function xy(i) {
  const r = i.getContext("2d"), s = Math.floor(jt / 5), o = 6;
  return x1.map((M) => ({ art: M, ground: M.g, flip: !1 })).concat(
    Yy.map(([M, V]) => ({ art: x1[M], ground: V, flip: !0 }))
  ).map((M, V) => {
    const W = V % 5 * s, L = Math.floor(V / 5) * s;
    r.fillStyle = M.ground, r.fillRect(W, L, s, s);
    const m = s - 2 * o;
    let U, b;
    M.art.a >= 1 ? (U = m, b = m / M.art.a) : (b = m, U = m * M.art.a);
    const H = W + (s - U) / 2, el = L + (s - b) / 2;
    return r.save(), r.beginPath(), r.rect(H, el, U, b), r.clip(), r.translate(H, el), M.flip && (r.translate(U, 0), r.scale(-1, 1)), r.fillStyle = M.ground, r.fillRect(0, 0, U, b), M.art.d(r, U, b), r.restore(), { a: M.art.a, uv: [(H + 1) / jt, (el + 1) / jt, (H + U - 1) / jt, (el + b - 1) / jt] };
  });
}
function qy(i) {
  let r = i != null && i.fontFamily ? String(i.fontFamily) : '"Helvetica Neue", Helvetica, Arial';
  /sans-serif|serif|monospace/.test(r) || (r += ", sans-serif");
  const s = parseFloat(i == null ? void 0 : i.fontSize) || 60;
  let o = 0;
  const O = i == null ? void 0 : i.letterSpacing;
  return typeof O == "string" ? O.endsWith("em") ? o = parseFloat(O) || 0 : O.endsWith("px") && (o = (parseFloat(O) || 0) / s) : typeof O == "number" && (o = O / s), { family: r, weight: (i == null ? void 0 : i.fontWeight) ?? 700, style: (i == null ? void 0 : i.fontStyle) ?? "normal", size: s, ls: o };
}
function Xy(i, r, s, o, O, M, V, W, L) {
  const m = i.getContext("2d"), U = o * L, b = `${s.style} ${s.weight} ${U}px ${s.family}`, H = `${s.style} ${s.weight} ${U * 0.42}px ${s.family}`, el = [];
  for (const Q of r) {
    const Pl = /[®™©°]/.test(Q), Zl = el[el.length - 1];
    Zl && Zl.s === Pl ? Zl.t += Q : el.push({ t: Q, s: Pl });
  }
  const xl = (Q) => {
    "letterSpacing" in Q && (Q.letterSpacing = `${s.ls * U}px`);
  };
  xl(m);
  const Hl = el.map((Q) => (m.font = Q.s ? H : b, m.measureText(Q.t).width));
  m.font = b;
  const cl = m.measureText("H").actualBoundingBoxAscent || U * 0.72, kl = W / 100, Vl = Math.max(0, V * L * (o / 60)), Wt = Hl.reduce((Q, Pl) => Q + Pl, 0) * kl, Nt = Math.ceil(U * 0.2);
  i.width = Math.max(2, Math.ceil(Wt + Vl + Nt * 2)), i.height = Math.max(2, Math.ceil(U * 1.3 + Vl + Nt * 2));
  const Bt = i.height / 2 + cl / 2 - Vl / 2;
  m.clearRect(0, 0, i.width, i.height), m.textBaseline = "alphabetic";
  const at = (Q, Pl, Zl) => {
    m.fillStyle = Zl;
    let dt = Nt;
    el.forEach((lt, pt) => {
      m.font = lt.s ? H : b, xl(m), m.save(), m.translate(dt + Q, (lt.s ? Bt - cl + cl * 0.42 : Bt) + Pl), m.scale(kl, 1), m.fillText(lt.t, 0, 0), m.restore(), dt += Hl[pt] * kl;
    });
  }, P = Math.ceil(Vl);
  for (let Q = P; Q >= 1; Q--) at(Q * 0.7, Q, By(M, O, 0.35 * (1 - Q / P)));
  return at(0, 0, O), { w: i.width / L, h: i.height / L };
}
const Gy = (i) => i && typeof i == "object" && "image" in i ? i.image : i, jy = (i) => i && typeof i == "object" && typeof i.offsetY == "number" ? i.offsetY : 0, Ly = 0.35, Qy = (i) => (Array.isArray(i) ? i : []).map((r) => {
  const s = Gy(r);
  return { src: typeof s == "string" ? s : s == null ? void 0 : s.src, offsetY: jy(r) };
}).filter((r) => typeof r.src == "string" && r.src.length > 0), Vy = `#version 300 es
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
}`, Zy = `#version 300 es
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
}`, Ky = `#version 300 es
precision highp float;
layout(location=0) in vec2 aCorner;
uniform vec2 uCenter;
uniform vec2 uHalf;
uniform float uZ;
out vec2 vUv;
void main(){
  gl_Position = vec4(uCenter + aCorner * uHalf, uZ, 1.0);
  vUv = vec2(aCorner.x * 0.5 + 0.5, 0.5 - aCorner.y * 0.5);
}`, Jy = `#version 300 es
precision highp float;
in vec2 vUv;
uniform sampler2D uTex;
uniform float uAlpha;
out vec4 o;
void main(){ o = texture(uTex, vUv) * uAlpha; }`, Fy = /* @__PURE__ */ new Map();
let rf = null;
function wy(i) {
  i = Cy(i);
  const { style: r } = i, s = i.background || "#000000", o = { ...Gi, ...i.advanced ?? {} }, O = vf.useRef(null), M = vf.useRef(null), V = vf.useRef(i);
  return V.current = i, vf.useEffect(() => {
    var hn, Oa, yf;
    const W = O.current, L = M.current;
    if (!W || !L) return;
    const m = L.getContext("webgl2", { antialias: !0, alpha: !0, premultipliedAlpha: !0 });
    if (!m) return;
    const U = (Y, G) => {
      const C = m.createShader(Y);
      if (m.shaderSource(C, G), m.compileShader(C), !m.getShaderParameter(C, m.COMPILE_STATUS)) throw new Error(m.getShaderInfoLog(C) || "shader");
      return C;
    }, b = (Y, G) => {
      const C = m.createProgram(), I = U(m.VERTEX_SHADER, Y), Nl = U(m.FRAGMENT_SHADER, G);
      if (m.attachShader(C, I), m.attachShader(C, Nl), m.linkProgram(C), !m.getProgramParameter(C, m.LINK_STATUS)) throw new Error(m.getProgramInfoLog(C) || "link");
      return m.deleteShader(I), m.deleteShader(Nl), C;
    }, H = (Y, G) => {
      const C = m.getUniformLocation(Y, G);
      if (C === null) throw new Error("uniform " + G);
      return C;
    }, el = b(Vy, Zy), xl = b(Ky, Jy), Hl = {
      rot: H(el, "uRot"),
      dist: H(el, "uDist"),
      f: H(el, "uF"),
      off: H(el, "uOff"),
      nf: H(el, "uNF"),
      art: H(el, "uArt"),
      up: H(el, "uUp"),
      bright: H(el, "uBright")
    }, cl = {
      center: H(xl, "uCenter"),
      half: H(xl, "uHalf"),
      z: H(xl, "uZ"),
      tex: H(xl, "uTex"),
      alpha: H(xl, "uAlpha")
    }, kl = m.createBuffer();
    m.bindBuffer(m.ARRAY_BUFFER, kl), m.bufferData(m.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), m.STATIC_DRAW);
    const Vl = m.createBuffer(), Wt = m.createVertexArray();
    m.bindVertexArray(Wt), m.bindBuffer(m.ARRAY_BUFFER, kl), m.enableVertexAttribArray(0), m.vertexAttribPointer(0, 2, m.FLOAT, !1, 0, 0), m.bindBuffer(m.ARRAY_BUFFER, Vl);
    const Nt = 56, Bt = [[1, 3, 0], [2, 3, 12], [3, 3, 24], [4, 4, 36], [5, 1, 52]];
    for (const [Y, G, C] of Bt)
      m.enableVertexAttribArray(Y), m.vertexAttribPointer(Y, G, m.FLOAT, !1, Nt, C), m.vertexAttribDivisor(Y, 1);
    const at = m.createVertexArray();
    m.bindVertexArray(at), m.bindBuffer(m.ARRAY_BUFFER, kl), m.enableVertexAttribArray(0), m.vertexAttribPointer(0, 2, m.FLOAT, !1, 0, 0), m.bindVertexArray(null);
    const P = m.getExtension("EXT_texture_filter_anisotropic"), Q = () => {
      const Y = m.createTexture();
      return m.bindTexture(m.TEXTURE_2D, Y), m.texImage2D(m.TEXTURE_2D, 0, m.RGBA, 1, 1, 0, m.RGBA, m.UNSIGNED_BYTE, new Uint8Array([244, 244, 243, 255])), m.texParameteri(m.TEXTURE_2D, m.TEXTURE_WRAP_S, m.CLAMP_TO_EDGE), m.texParameteri(m.TEXTURE_2D, m.TEXTURE_WRAP_T, m.CLAMP_TO_EDGE), m.texParameteri(m.TEXTURE_2D, m.TEXTURE_MIN_FILTER, m.LINEAR), m.texParameteri(m.TEXTURE_2D, m.TEXTURE_MAG_FILTER, m.LINEAR), Y;
    }, Pl = (Y, G, C) => {
      if (m.bindTexture(m.TEXTURE_2D, Y), m.pixelStorei(m.UNPACK_PREMULTIPLY_ALPHA_WEBGL, !0), m.pixelStorei(m.UNPACK_FLIP_Y_WEBGL, !1), m.texImage2D(m.TEXTURE_2D, 0, m.RGBA, m.RGBA, m.UNSIGNED_BYTE, G), C) {
        if (m.generateMipmap(m.TEXTURE_2D), m.texParameteri(m.TEXTURE_2D, m.TEXTURE_MIN_FILTER, m.LINEAR_MIPMAP_LINEAR), P) {
          const I = m.getParameter(P.MAX_TEXTURE_MAX_ANISOTROPY_EXT) || 1;
          m.texParameterf(m.TEXTURE_2D, P.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, I));
        }
      } else
        m.texParameteri(m.TEXTURE_2D, m.TEXTURE_MIN_FILTER, m.LINEAR);
    }, Zl = Q(), dt = Q(), lt = Q(), pt = document.createElement("canvas");
    pt.width = pt.height = jt;
    const Su = xy(pt);
    Pl(Zl, pt, !0);
    const Kl = Fy;
    let N = 0;
    const Z = document.createElement("canvas");
    Z.width = Z.height = jt;
    let K = "", yl = [];
    const Sl = (Y, G, C) => {
      const I = Y.map((nl) => nl.src);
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
      const Nl = Y.map((nl) => nl.src + "@" + nl.offsetY).join("|") + "#" + N + G + C;
      if (Nl === K) return;
      K = Nl;
      const Cl = Z.getContext("2d");
      Cl.clearRect(0, 0, jt, jt);
      const ml = Math.floor(jt / 6), ql = Math.floor(jt / 5), Jl = 6;
      let w = !1;
      if (yl = I.slice(0, 30).map((nl, jl) => {
        const tt = Kl.get(nl);
        if (!tt || !tt.ok) return null;
        const Fl = tt.img.naturalWidth || 512, Ll = tt.img.naturalHeight || 512, nt = Fl / Ll, yt = ho(nt, 0.65, 1.45), gt = jl % 6 * ml, Ut = Math.floor(jl / 6) * ql;
        Cl.fillStyle = G, Cl.fillRect(gt, Ut, ml, ql);
        const ft = ml - 2 * Jl, Qt = ql - 2 * Jl;
        let wl = ft, Wl = wl / yt;
        Wl > Qt && (Wl = Qt, wl = Wl * yt);
        const It = gt + (ml - wl) / 2, iu = Ut + (ql - Wl) / 2, Vt = C / 100 * Math.min(wl, Wl), it = wl - 2 * Vt, dl = Wl - 2 * Vt, El = Math.max(it / Fl, dl / Ll), ut = ho(Y[jl].offsetY / 250, -1, 1), Ml = 1 + Ly * Math.abs(ut), At = it / El / Ml, Bu = dl / El / Ml;
        try {
          Cl.drawImage(tt.img, (Fl - At) / 2, (Ll - Bu) * (0.5 - 0.5 * ut), At, Bu, It + Vt, iu + Vt, it, dl);
        } catch {
          return null;
        }
        return w = !0, { a: yt, uv: [(It + 1) / jt, (iu + 1) / jt, (It + wl - 1) / jt, (iu + Wl - 1) / jt] };
      }), w)
        try {
          Pl(dt, Z, !0);
        } catch {
          yl = yl.map(() => null);
        }
    };
    let Lt = "", fu = 0;
    const Fu = (Y, G) => {
      const C = py(Math.round(G.seed)), I = Su.map((w, nl) => nl);
      for (let w = I.length - 1; w > 0; w--) {
        const nl = Math.floor(C() * (w + 1)), jl = I[w];
        I[w] = I[nl], I[nl] = jl;
      }
      const Nl = Math.sqrt(4 * Math.PI / Y), Cl = Math.sqrt(64 / Y) * (G.cardSize / 100), ml = new Float32Array(Y * 14);
      for (let w = 0; w < Y; w++) {
        const nl = 1 - 2 * (w + 0.5) / Y, jl = Math.sqrt(Math.max(0, 1 - nl * nl)), tt = w * Uy;
        let Fl = jl * Math.cos(tt), Ll = nl, nt = jl * Math.sin(tt), yt = nt, gt = 0, Ut = -Fl;
        const ft = Math.hypot(yt, gt, Ut) || 1;
        yt /= ft, Ut /= ft;
        const Qt = Ll * Ut - nt * gt, wl = nt * yt - Fl * Ut, Wl = Fl * gt - Ll * yt, It = G.jitter / 100 * Nl, iu = (C() * 2 - 1) * It, Vt = (C() * 2 - 1) * It;
        Fl += yt * iu + Qt * Vt, Ll += gt * iu + wl * Vt, nt += Ut * iu + Wl * Vt;
        const it = Math.hypot(Fl, Ll, nt) || 1;
        Fl /= it, Ll /= it, nt /= it;
        let dl = -Fl * Ll, El = 1 - Ll * Ll, ut = -nt * Ll, Ml = Math.hypot(dl, El, ut);
        Ml < 1e-4 && (dl = 0, El = 0, ut = 1, Ml = 1), dl /= Ml, El /= Ml, ut /= Ml;
        const At = El * nt - ut * Ll, Bu = ut * Fl - dl * nt, he = dl * Ll - El * Fl, pu = (C() * 2 - 1) * G.roll * mn, Au = Math.cos(pu), bu = Math.sin(pu), Iu = At * Au + dl * bu, Se = Bu * Au + El * bu, Ie = he * Au + ut * bu, Ee = dl * Au - At * bu, ct = El * Au - Bu * bu, gf = ut * Au - he * bu, Sn = Math.min(G.cardMin, G.cardMax), hf = Math.max(G.cardMin, G.cardMax), cu = (Sn + (hf - Sn) * C()) / 100 * Cl, ku = yl.length ? yl[w % yl.length] : null, ke = ku || Su[I[w % Su.length]], Pe = ke.a, Ma = Pe >= 1 ? cu : cu * Pe, En = Pe >= 1 ? cu / Pe : cu, sl = 1 + 3e-3 * (w % 4), bt = w * 14;
        ml[bt] = Fl * sl, ml[bt + 1] = Ll * sl, ml[bt + 2] = nt * sl, ml[bt + 3] = Iu * Ma / 2, ml[bt + 4] = Se * Ma / 2, ml[bt + 5] = Ie * Ma / 2, ml[bt + 6] = Ee * En / 2, ml[bt + 7] = ct * En / 2, ml[bt + 8] = gf * En / 2, ml[bt + 9] = ke.uv[0], ml[bt + 10] = ke.uv[1], ml[bt + 11] = ke.uv[2], ml[bt + 12] = ke.uv[3], ml[bt + 13] = ku ? 1 : 0;
      }
      const ql = Array.from({ length: Y }, (w, nl) => nl).sort((w, nl) => w % 4 - nl % 4 || w - nl), Jl = new Float32Array(ml.length);
      for (let w = 0; w < Y; w++) Jl.set(ml.subarray(ql[w] * 14, ql[w] * 14 + 14), w * 14);
      m.bindBuffer(m.ARRAY_BUFFER, Vl), m.bufferData(m.ARRAY_BUFFER, Jl, m.STATIC_DRAW), fu = Y;
    }, y = document.createElement("canvas");
    let D = "", q = { w: 0, h: 0 }, X = 0;
    const $ = document.fonts, ol = () => {
      X++;
    };
    (hn = $ == null ? void 0 : $.addEventListener) == null || hn.call($, "loadingdone", ol), (yf = (Oa = $ == null ? void 0 : $.ready) == null ? void 0 : Oa.then) == null || yf.call(Oa, ol);
    const gl = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null, B = rf && performance.now() - rf.at < 1500 ? rf : null;
    rf = null;
    let J = B ? B.theta : 0, $t = !1, we = 0, Nu = 0, Yt = 0;
    const Ol = B ? B.rot.slice() : [1, 0, 0, 0, 1, 0, 0, 0, 1];
    let ll = B ? B.vx : 0, Bl = B ? B.vy : 0;
    const Xl = [1, 0, 0, 0, 1, 0, 0, 0, 1], Eu = (Y, G, C) => {
      if (!C) return;
      let I = Xl[0] * Y + Xl[3] * G, Nl = Xl[1] * Y + Xl[4] * G, Cl = Xl[2] * Y + Xl[5] * G;
      const ml = Math.sqrt(I * I + Nl * Nl + Cl * Cl) || 1;
      I /= ml, Nl /= ml, Cl /= ml;
      const ql = Math.cos(C), Jl = Math.sin(C), w = 1 - ql, nl = w * I * I + ql, jl = w * I * Nl - Jl * Cl, tt = w * I * Cl + Jl * Nl, Fl = w * I * Nl + Jl * Cl, Ll = w * Nl * Nl + ql, nt = w * Nl * Cl - Jl * I, yt = w * I * Cl - Jl * Nl, gt = w * Nl * Cl + Jl * I, Ut = w * Cl * Cl + ql;
      for (let ft = 0; ft < 3; ft++) {
        const Qt = Ol[ft], wl = Ol[3 + ft], Wl = Ol[6 + ft];
        Ol[ft] = nl * Qt + jl * wl + tt * Wl, Ol[3 + ft] = Fl * Qt + Ll * wl + nt * Wl, Ol[6 + ft] = yt * Qt + gt * wl + Ut * Wl;
      }
    };
    let me = !1, wu = !1, Wu = 0, Ta = 0, de = 0, We = 0, yn = 300;
    const Tu = () => ({ ...Gi, ...V.current.advanced ?? {} }), Aa = (Y) => {
      if (Y.target !== L || me || Y.pointerType === "touch") return;
      const G = L.offsetWidth || 1, C = L.offsetHeight || 1;
      Wu = Y.offsetX / G * 2 - 1, Ta = Y.offsetY / C * 2 - 1, wu = !0;
    }, ba = () => {
      wu = !1;
    }, gn = (Y) => {
      const G = Tu(), C = performance.now(), I = Y.clientX - we, Nl = Y.clientY - Nu;
      we = Y.clientX, Nu = Y.clientY;
      const Cl = 1 / Math.max(50, yn) * (G.dragStrength / 50) * (G.hover / 50), ml = Nl * Cl, ql = I * Cl;
      Eu(ml, ql, Math.sqrt(ml * ml + ql * ql));
      const Jl = Math.max(8e-3, (C - Yt) / 1e3);
      Yt = C, ll = ll * 0.6 + ml / Jl * 0.4, Bl = Bl * 0.6 + ql / Jl * 0.4;
      const w = Math.sqrt(ll * ll + Bl * Bl);
      w > 6 && (ll *= 6 / w, Bl *= 6 / w);
    }, $u = () => {
      $t = !1, window.removeEventListener("pointermove", gn), window.removeEventListener("pointerup", $u), window.removeEventListener("pointercancel", $u), performance.now() - Yt > 120 && (ll = Bl = 0);
    }, Cu = () => {
      me = !1, window.removeEventListener("pointerup", Cu), window.removeEventListener("pointercancel", Cu);
    }, _a = (Y) => {
      Tu().hover <= 0 || (me = !0, window.addEventListener("pointerup", Cu), window.addEventListener("pointercancel", Cu), $t = !0, we = Y.clientX, Nu = Y.clientY, Yt = performance.now(), ll = Bl = 0, window.addEventListener("pointermove", gn), window.addEventListener("pointerup", $u), window.addEventListener("pointercancel", $u));
    };
    W.addEventListener("pointermove", Aa), W.addEventListener("pointerleave", ba), W.addEventListener("pointerdown", _a);
    let Uu = W.offsetWidth, Hu = W.offsetHeight;
    const mf = new ResizeObserver(() => {
      Uu = W.offsetWidth, Hu = W.offsetHeight;
    });
    mf.observe(W), m.useProgram(el), m.uniform1i(Hl.art, 0), m.uniform1i(Hl.up, 1), m.useProgram(xl), m.uniform1i(cl.tex, 2);
    const Ct = (Y) => {
      const G = V.current, C = { ...Gi, ...G.advanced ?? {} };
      if (!Uu || !Hu) return;
      const I = Math.min(2, window.devicePixelRatio || 1), Nl = Math.max(1, Math.round(Uu * I)), Cl = Math.max(1, Math.round(Hu * I));
      (L.width !== Nl || L.height !== Cl) && (L.width = Nl, L.height = Cl), Sl(Qy(G.images ?? Ry), C.groundColor, C.imagePad);
      const ml = ho(Math.round(G.count ?? 72), 4, 200), ql = [ml, C.seed, C.cardSize, C.cardMin, C.cardMax, C.jitter, C.roll, K].join("|");
      ql !== Lt && (Lt = ql, Fu(ml, C));
      const Jl = G.speed ?? 50, w = gl && gl.matches ? 0 : C.spinRate * mn * (Jl / 50);
      if (J += w * Y, !$t && (ll || Bl)) {
        const Ml = Math.exp(-(0.5 + C.damping / 100 * 6) * Y);
        ll *= Ml, Bl *= Ml, Math.abs(ll) + Math.abs(Bl) < 1e-4 && (ll = Bl = 0), Eu(ll * Y, Bl * Y, Math.sqrt(ll * ll + Bl * Bl) * Y);
      }
      const nl = C.hover / 50, jl = wu ? Wu * C.hoverTilt * mn * nl : 0, tt = wu ? Ta * C.hoverTilt * mn * nl * 0.3 : 0, Fl = 1 - Math.exp(-Y * (1 + C.hoverEase / 100 * 12));
      de += (jl - de) * Fl, We += (tt - We) * Fl;
      const Ll = C.startAngle * mn + J + de, nt = -C.tilt * mn + We, yt = Math.cos(Ll), gt = Math.sin(Ll), Ut = Math.cos(nt), ft = Math.sin(nt);
      Xl[0] = yt, Xl[1] = 0, Xl[2] = gt, Xl[3] = ft * gt, Xl[4] = Ut, Xl[5] = -ft * yt, Xl[6] = -Ut * gt, Xl[7] = ft, Xl[8] = Ut * yt;
      const Qt = new Float32Array(9);
      for (let Ml = 0; Ml < 3; Ml++)
        for (let At = 0; At < 3; At++)
          Qt[At * 3 + Ml] = Xl[Ml * 3] * Ol[At] + Xl[Ml * 3 + 1] * Ol[3 + At] + Xl[Ml * 3 + 2] * Ol[6 + At];
      const wl = Math.max(1.5, C.distance / 10), Wl = Math.min(Hu * 0.425, Uu * 0.45) * ((G.scale ?? 100) / 100);
      yn = Wl;
      const It = Wl / (Hu / 2) * Math.sqrt(wl * wl - 1), iu = It * Hu / Uu, Vt = C.offsetX / 50, it = -C.offsetY / 50, dl = Math.max(0.05, wl - 1.6), El = wl + 1.6;
      m.viewport(0, 0, Nl, Cl), m.clearColor(0, 0, 0, 0), m.clear(m.COLOR_BUFFER_BIT | m.DEPTH_BUFFER_BIT), m.enable(m.DEPTH_TEST), m.depthFunc(m.LESS), m.depthMask(!0), m.disable(m.BLEND), m.disable(m.CULL_FACE), m.useProgram(el), m.uniformMatrix3fv(Hl.rot, !1, Qt), m.uniform1f(Hl.dist, wl), m.uniform2f(Hl.f, iu, It), m.uniform2f(Hl.off, Vt, it), m.uniform2f(Hl.nf, dl, El), m.uniform1f(Hl.bright, C.cardBrightness / 100), m.activeTexture(m.TEXTURE0), m.bindTexture(m.TEXTURE_2D, Zl), m.activeTexture(m.TEXTURE1), m.bindTexture(m.TEXTURE_2D, dt), m.depthFunc(m.ALWAYS), m.enable(m.BLEND), m.blendFunc(m.ONE, m.ONE_MINUS_SRC_ALPHA), m.bindVertexArray(Wt), m.drawArraysInstanced(m.TRIANGLE_STRIP, 0, 4, fu), m.disable(m.BLEND), m.depthFunc(m.LESS);
      const ut = String(G.text ?? "GLOBE");
      if (G.showText !== !1 && ut.trim().length) {
        const Ml = qy(G.font), At = Ml.size * (Wl / 340), Bu = String(G.textColor ?? "#A8A8A9"), he = [ut, Ml.family, Ml.weight, Ml.style, Ml.ls, Math.round(At * I), Bu, C.sideColor, C.extrude, C.condense, X].join("|");
        he !== D && (D = he, q = Xy(y, ut, Ml, At, Bu, C.sideColor, C.extrude, C.condense, I), Pl(lt, y, !1));
        const pu = (El + dl) / (El - dl) - 2 * El * dl / ((El - dl) * wl);
        m.depthMask(!1), m.enable(m.BLEND), m.blendFunc(m.ONE, m.ONE_MINUS_SRC_ALPHA), m.useProgram(xl), m.uniform2f(cl.center, Vt, it - C.textOffset / 100 * (Wl / (Hu / 2))), m.uniform2f(cl.half, q.w / Uu, q.h / Hu), m.uniform1f(cl.z, pu), m.uniform1f(cl.alpha, C.textOpacity / 100), m.activeTexture(m.TEXTURE2), m.bindTexture(m.TEXTURE_2D, lt), m.bindVertexArray(at), m.drawArrays(m.TRIANGLE_STRIP, 0, 4), m.depthMask(!0);
      }
      m.bindVertexArray(null);
    };
    let ye = 0, $e = 0, za = !0;
    const ge = (Y) => {
      if (!za) {
        ye = 0;
        return;
      }
      ye = requestAnimationFrame(ge);
      const G = $e ? Math.min((Y - $e) / 1e3, 1 / 20) : 0;
      $e = Y, Ct(G);
    }, df = new IntersectionObserver(([Y]) => {
      za = Y.isIntersecting, za && !ye && ($e = 0, ye = requestAnimationFrame(ge));
    });
    return df.observe(W), Ct(0), ye = requestAnimationFrame(ge), () => {
      var Y;
      rf = { theta: J, rot: Ol.slice(), vx: ll, vy: Bl, at: performance.now() }, cancelAnimationFrame(ye), mf.disconnect(), df.disconnect(), W.removeEventListener("pointermove", Aa), W.removeEventListener("pointerleave", ba), W.removeEventListener("pointerdown", _a), window.removeEventListener("pointermove", gn), window.removeEventListener("pointerup", $u), window.removeEventListener("pointercancel", $u), window.removeEventListener("pointerup", Cu), window.removeEventListener("pointercancel", Cu), (Y = $ == null ? void 0 : $.removeEventListener) == null || Y.call($, "loadingdone", ol), m.deleteTexture(Zl), m.deleteTexture(dt), m.deleteTexture(lt), m.deleteBuffer(kl), m.deleteBuffer(Vl), m.deleteVertexArray(Wt), m.deleteVertexArray(at), m.deleteProgram(el), m.deleteProgram(xl);
    };
  }, []), /* @__PURE__ */ dn.jsxs(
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
        background: s,
        // both axes drag the globe, so the browser takes no pan here
        touchAction: "none",
        userSelect: "none",
        ...r
      },
      children: [
        /* @__PURE__ */ dn.jsx("canvas", { ref: M, style: { position: "absolute", inset: 0, width: "100%", height: "100%", display: "block" } }),
        o.vignette > 0 && /* @__PURE__ */ dn.jsx(
          "div",
          {
            style: {
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,${o.vignette / 100 * 0.85}) 100%)`
            }
          }
        ),
        o.grain > 0 && /* @__PURE__ */ dn.jsx(
          "div",
          {
            style: {
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              backgroundImage: Hy,
              backgroundSize: "160px 160px",
              opacity: o.grain / 100 * 0.3
            }
          }
        )
      ]
    }
  );
}
const Wy = "originkit-photo-card-globe-root";
let Fe = null;
function q1() {
  const i = document.getElementById(Wy);
  i && (Fe && (Fe.unmount(), Fe = null), Fe = Dy.createRoot(i), Fe.render(
    /* @__PURE__ */ dn.jsx(vf.StrictMode, { children: /* @__PURE__ */ dn.jsx(
      wy,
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
    ) })
  ));
}
document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", q1, { once: !0 }) : q1();
window.addEventListener("beforeunload", () => {
  Fe && (Fe.unmount(), Fe = null);
});
