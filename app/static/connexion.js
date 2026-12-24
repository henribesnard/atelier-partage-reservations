/*
 * Écran de connexion : POST /api/v1/auth/login, puis /disponibilite.
 * Un échec affiche le message neutre renvoyé par l'API dans la zone
 * aria-live, sans indiquer si c'est l'identifiant ou le mot de passe qui
 * est faux.
 */
(function () {
  'use strict';

  var A = window.Atelier;
  var AFTER_LOGIN_PAGE = '/disponibilite';
  var TEXTS = {
    missingFields: 'Saisissez votre identifiant et votre mot de passe.',
    connecting: 'Connexion en cours…'
  };

  var form = document.getElementById('formulaire-connexion');
  var loginInput = document.getElementById('identifiant');
  var passwordInput = document.getElementById('mot-de-passe');
  var button = document.getElementById('bouton-connexion');
  var message = document.getElementById('message-connexion');
  var expiredNotice = document.getElementById('session-expiree');

  if (new URLSearchParams(window.location.search).get('session') === 'expiree') {
    expiredNotice.hidden = false;
  }

  function showError(text) {
    A.setText(message, text);
    button.disabled = false;
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var login = loginInput.value.trim();
    var password = passwordInput.value;
    if (!login || !password) {
      showError(TEXTS.missingFields);
      (login ? passwordInput : loginInput).focus();
      return;
    }

    button.disabled = true;
    A.setText(message, TEXTS.connecting);
    A.request('/auth/login', {
      method: 'POST',
      body: { login: login, password: password },
      redirectOn401: false
    }).then(
      function () {
        A.goTo(AFTER_LOGIN_PAGE);
      },
      function (error) {
        // Message neutre de l'API (« Identifiant ou mot de passe
        // incorrect. ») ou message d'erreur réseau.
        passwordInput.value = '';
        showError(error.message);
        passwordInput.focus();
      }
    );
  });
})();
