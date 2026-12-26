/*
 * Atelier partagé – fonctions communes de l'interface.
 *
 * - Appels d'API : fetch avec credentials 'same-origin' ; les méthodes qui
 *   modifient l'état portent l'en-tête X-CSRF-Token, obtenu par
 *   GET /api/v1/auth/me.
 * - Une réponse 401 renvoie vers /connexion ; une erreur réseau est
 *   signalée sans être présentée comme un succès.
 * - Dates et heures en français, fuseau Europe/Paris (Intl.DateTimeFormat).
 * - Le texte est toujours écrit avec textContent, jamais interprété comme HTML.
 */
(function () {
  'use strict';

  var API = '/api/v1';
  var CSRF_HEADER = 'X-CSRF-Token';
  var TIME_ZONE = 'Europe/Paris';
  var LOGIN_PAGE = '/connexion';
  var EXPIRED_LOGIN_PAGE = '/connexion?session=expiree';
  var ADMIN_ROLE = 'administrateur';

  var MESSAGES = {
    network: 'Impossible de joindre le serveur. Vérifiez qu\'il est lancé, puis réessayez.',
    sessionExpired: 'Votre session a expiré. Reconnectez-vous pour continuer.',
    redirecting: 'Session expirée : retour à la page de connexion…',
    unexpected: 'Une erreur inattendue est survenue. Réessayez plus tard.',
    logoutFailed: 'La déconnexion a échoué. Réessayez.'
  };

  var csrfToken = null;

  /*
   * Erreur d'appel : kind vaut 'network', 'session' ou 'api' ; details
   * reprend erreur.details de l'API (null s'il est absent).
   */
  function ApiCallError(kind, message, status, code, details) {
    this.name = 'ApiCallError';
    this.kind = kind;
    this.message = message;
    this.status = status || 0;
    this.code = code || '';
    this.details = details === undefined ? null : details;
  }
  ApiCallError.prototype = Object.create(Error.prototype);
  ApiCallError.prototype.constructor = ApiCallError;

  function setText(element, text) {
    if (element) {
      element.textContent = text === undefined || text === null ? '' : String(text);
    }
  }

  function createElement(tagName, text, className) {
    var element = document.createElement(tagName);
    if (text !== undefined && text !== null) {
      element.textContent = String(text);
    }
    if (className) {
      element.className = className;
    }
    return element;
  }

  function clearElement(element) {
    while (element && element.firstChild) {
      element.removeChild(element.firstChild);
    }
  }

  function goTo(path) {
    window.location.assign(path);
  }

  function redirectToLogin(expired) {
    csrfToken = null;
    goTo(expired ? EXPIRED_LOGIN_PAGE : LOGIN_PAGE);
  }

  function readJson(response) {
    return response.text().then(function (text) {
      if (!text) {
        return null;
      }
      try {
        return JSON.parse(text);
      } catch (error) {
        return null;
      }
    });
  }

  function errorFromBody(status, body) {
    var erreur = body && body.erreur ? body.erreur : null;
    var message = erreur && typeof erreur.message === 'string' ? erreur.message : MESSAGES.unexpected;
    var code = erreur && typeof erreur.code === 'string' ? erreur.code : '';
    var details = erreur && erreur.details ? erreur.details : null;
    return new ApiCallError(status === 401 ? 'session' : 'api', message, status, code, details);
  }

  /*
   * Appel brut de l'API. options : method, body (objet envoyé en JSON),
   * csrf (jeton à joindre), redirectOn401 (true par défaut), timeoutMs
   * (délai maximal de réponse, aucun par défaut).
   * Résout avec le corps JSON (null pour 204) ; rejette avec ApiCallError.
   */
  function request(path, options) {
    options = options || {};
    var method = (options.method || 'GET').toUpperCase();
    var headers = { 'Accept': 'application/json' };
    var init = { method: method, credentials: 'same-origin', headers: headers };
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    if (options.csrf) {
      headers[CSRF_HEADER] = options.csrf;
    }
    var redirectOn401 = options.redirectOn401 !== false;

    // Délai facultatif (options.timeoutMs, en millisecondes) : passé ce
    // délai sans réponse complète, l'appel est interrompu (AbortController)
    // et rejeté comme une erreur réseau, avec timedOut = true. Sans délai,
    // l'appel n'est pas borné (comportement par défaut inchangé).
    var timeoutMs = Number(options.timeoutMs) || 0;
    var timer = null;
    var timedOut = false;
    if (timeoutMs > 0 && typeof AbortController === 'function') {
      var controller = new AbortController();
      init.signal = controller.signal;
      timer = setTimeout(function () {
        timedOut = true;
        controller.abort();
      }, timeoutMs);
    }
    function stopTimer() {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
    }
    function networkError() {
      stopTimer();
      var error = new ApiCallError('network', MESSAGES.network);
      error.timedOut = timedOut;
      return error;
    }

    return fetch(API + path, init).then(
      function (response) {
        return readJson(response).then(function (body) {
          stopTimer();
          if (response.ok) {
            return body;
          }
          var error = errorFromBody(response.status, body);
          if (response.status === 401 && redirectOn401) {
            redirectToLogin(options.expiredOn401 !== false);
          }
          throw error;
        }, function (readError) {
          // Corps interrompu par le délai : résultat de l'appel inconnu.
          if (timedOut) {
            throw networkError();
          }
          stopTimer();
          throw readError;
        });
      },
      function () {
        throw networkError();
      }
    );
  }

  /* Utilisateur connecté ; mémorise le jeton anti-CSRF de la session. */
  function fetchCurrentUser(options) {
    return request('/auth/me', options).then(function (body) {
      csrfToken = body && body.csrf_token ? body.csrf_token : null;
      return body ? body.user : null;
    });
  }

  function getCsrfToken() {
    if (csrfToken) {
      return Promise.resolve(csrfToken);
    }
    return fetchCurrentUser().then(function () {
      return csrfToken;
    });
  }

  /*
   * Appel de l'API par une page connectée : GET sans jeton ; toute autre
   * méthode porte X-CSRF-Token. Une réponse 401 renvoie vers /connexion.
   */
  function api(path, options) {
    options = options || {};
    var method = (options.method || 'GET').toUpperCase();
    if (method === 'GET' || method === 'HEAD') {
      return request(path, options);
    }
    return getCsrfToken().then(function (token) {
      var withToken = {};
      for (var key in options) {
        if (Object.prototype.hasOwnProperty.call(options, key)) {
          withToken[key] = options[key];
        }
      }
      withToken.csrf = token;
      return request(path, withToken);
    });
  }

  /* Déconnexion : POST /api/v1/auth/logout avec X-CSRF-Token, puis /connexion. */
  function logout() {
    return api('/auth/logout', { method: 'POST', redirectOn401: false }).then(
      function () {
        redirectToLogin(false);
      },
      function (error) {
        if (error.kind === 'session') {
          // Session déjà terminée : rien à fermer côté serveur.
          redirectToLogin(false);
          return;
        }
        throw error;
      }
    );
  }

  /* --- Dates et heures (français, Europe/Paris) ----------------------- */

  var dateFormatter = new Intl.DateTimeFormat('fr-FR', {
    timeZone: TIME_ZONE,
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  });
  var timeFormatter = new Intl.DateTimeFormat('fr-FR', {
    timeZone: TIME_ZONE,
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23'
  });
  var partsFormatter = new Intl.DateTimeFormat('en-GB', {
    timeZone: TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23'
  });

  function toDate(value) {
    return value instanceof Date ? value : new Date(value);
  }

  /* « lundi 3 juin 2030 » */
  function formatDate(value) {
    return dateFormatter.format(toDate(value));
  }

  /* « 08 h 00 » */
  function formatTime(value) {
    var parts = parisParts(toDate(value));
    return parts.hour + ' h ' + parts.minute;
  }

  /* « lundi 3 juin 2030 à 08 h 00 » */
  function formatDateTime(value) {
    return formatDate(value) + ' à ' + formatTime(value);
  }

  /* Date et heure de Paris d'un instant : chaînes à deux chiffres. */
  function parisParts(date) {
    var result = {};
    partsFormatter.formatToParts(date).forEach(function (part) {
      if (part.type !== 'literal') {
        result[part.type] = part.value;
      }
    });
    if (result.hour === '24') {
      result.hour = '00';
    }
    return {
      year: result.year,
      month: result.month,
      day: result.day,
      hour: result.hour,
      minute: result.minute
    };
  }

  /* Date du jour à Paris, au format AAAA-MM-JJ (champ <input type="date">). */
  function todayInParis(now) {
    var parts = parisParts(now || new Date());
    return parts.year + '-' + parts.month + '-' + parts.day;
  }

  /*
   * Date et heure de Paris d'un instant ISO 8601 (par exemple le champ now
   * de GET /api/v1/availability), au format 'AAAA-MM-JJTHH:MM:SS', ou null
   * s'il est illisible. Deux valeurs de ce format se comparent comme des
   * chaînes ; les créneaux (08 h 00 à 22 h 00) ne tombent jamais dans
   * l'heure répétée du changement d'heure. Les décalages de Paris étant des
   * heures entières, les secondes sont celles de l'instant UTC.
   */
  function parisDateTimeKey(value) {
    var time = typeof value === 'string' ? Date.parse(value) : NaN;
    if (isNaN(time)) {
      return null;
    }
    var date = new Date(time);
    var parts = parisParts(date);
    var seconds = date.getUTCSeconds();
    return parts.year + '-' + parts.month + '-' + parts.day + 'T' + parts.hour + ':' + parts.minute
      + ':' + (seconds < 10 ? '0' + seconds : String(seconds));
  }

  /* --- Navigation commune -------------------------------------------- */

  /* Rôle renvoyé par GET /api/v1/auth/me : sert seulement à l'affichage. */
  function isAdmin(user) {
    return Boolean(user && user.role === ADMIN_ROLE);
  }

  /*
   * Branche la navigation d'une page connectée : nom de l'utilisateur,
   * lien « Administration » (montré seulement si GET /api/v1/auth/me
   * renvoie le rôle administrateur ; l'API refuse de toute façon les routes
   * d'administration à un membre) et bouton de déconnexion.
   * statusElement reçoit les messages d'échec.
   */
  function initNavigation(user, statusElement) {
    var userElement = document.getElementById('utilisateur');
    if (user) {
      setText(userElement, 'Connecté : ' + user.display_name);
    }
    var adminLink = document.getElementById('lien-administration');
    if (adminLink) {
      adminLink.hidden = !isAdmin(user);
    }
    var button = document.getElementById('deconnexion');
    if (!button) {
      return;
    }
    button.addEventListener('click', function () {
      button.disabled = true;
      logout().catch(function (error) {
        button.disabled = false;
        setText(statusElement, error.kind === 'network' ? MESSAGES.network : MESSAGES.logoutFailed);
      });
    });
  }

  window.Atelier = {
    API: API,
    CSRF_HEADER: CSRF_HEADER,
    TIME_ZONE: TIME_ZONE,
    ADMIN_ROLE: ADMIN_ROLE,
    MESSAGES: MESSAGES,
    ApiCallError: ApiCallError,
    setText: setText,
    createElement: createElement,
    clearElement: clearElement,
    goTo: goTo,
    redirectToLogin: redirectToLogin,
    request: request,
    api: api,
    fetchCurrentUser: fetchCurrentUser,
    getCsrfToken: getCsrfToken,
    logout: logout,
    formatDate: formatDate,
    formatTime: formatTime,
    formatDateTime: formatDateTime,
    parisParts: parisParts,
    todayInParis: todayInParis,
    parisDateTimeKey: parisDateTimeKey,
    isAdmin: isAdmin,
    initNavigation: initNavigation
  };
})();
