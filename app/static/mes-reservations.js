/*
 * Écran « Mes réservations » : GET /api/v1/bookings (toutes les pages),
 * puis POST /api/v1/bookings/{id}/cancel.
 *
 * Les réservations de l'utilisateur connecté sont réparties en deux listes :
 * - « À venir » : réservations confirmées qui ne sont pas terminées
 *   (états « Confirmée » et « En cours ») ;
 * - « Historique » : réservations terminées ou annulées (« Terminée »,
 *   « Annulée »).
 * L'état affiché se déduit du statut renvoyé par l'API et de l'heure du
 * navigateur ; l'API reste seule juge au moment d'annuler.
 *
 * Le bouton « Annuler la réservation » n'est proposé que pour une
 * réservation confirmée qui n'a pas commencé. Il demande une confirmation,
 * puis affiche le succès seulement si l'API renvoie la réservation annulée ;
 * sinon le message d'erreur de l'API (409 compris) est affiché.
 * Le texte est toujours écrit avec textContent.
 */
(function () {
  'use strict';

  var A = window.Atelier;

  var MAX_PAGES = 100;
  var TYPE_LABELS = { salle: 'Salle', equipement: 'Équipement' };

  var STATE_LABELS = {
    confirmed: 'Confirmée',
    ongoing: 'En cours',
    finished: 'Terminée',
    cancelled: 'Annulée'
  };

  var TEXTS = {
    loading: 'Chargement de vos réservations…',
    empty: 'Vous n\'avez encore aucune réservation.',
    cancelQuestionPrefix: 'Annuler la réservation du ',
    cancelQuestionSuffix: ' ? Le créneau sera libéré pour les autres membres.',
    cancelAborted: 'Annulation abandonnée : la réservation est conservée.',
    cancelling: 'Annulation en cours…',
    cancelledPrefix: 'Réservation annulée : le créneau du ',
    cancelledSuffix: ' est libéré.',
    cancelFailedPrefix: 'Annulation impossible : ',
    cancelButton: 'Annuler la réservation'
  };

  var status = document.getElementById('etat');
  var actionMessage = document.getElementById('message-action');
  var upcomingList = document.getElementById('liste-a-venir');
  var historyList = document.getElementById('liste-historique');
  var upcomingEmpty = document.getElementById('vide-a-venir');
  var historyEmpty = document.getElementById('vide-historique');

  var currentUser = null;
  var bookings = [];
  var requestNumber = 0;

  function showStatus(text) {
    A.setText(status, text);
  }

  function showAction(text) {
    A.setText(actionMessage, text);
  }

  /* --- États ---------------------------------------------------------------- */

  /* État affiché : 'confirmed', 'ongoing', 'finished' ou 'cancelled'. */
  function stateOf(booking, now) {
    if (booking.status === 'annulee') {
      return 'cancelled';
    }
    var start = new Date(booking.start).getTime();
    var end = new Date(booking.end).getTime();
    if (now < start) {
      return 'confirmed';
    }
    if (now < end) {
      return 'ongoing';
    }
    return 'finished';
  }

  function isUpcoming(state) {
    return state === 'confirmed' || state === 'ongoing';
  }

  /* Seule une réservation confirmée non commencée peut être annulée ici. */
  function canCancel(booking, now) {
    return booking.status === 'confirmee' && stateOf(booking, now) === 'confirmed';
  }

  /* « lundi 3 juin 2030 de 10 h 00 à 10 h 30 » */
  function slotText(booking) {
    return A.formatDate(booking.start) + ' de ' + A.formatTime(booking.start) + ' à ' + A.formatTime(booking.end);
  }

  /* --- Affichage -------------------------------------------------------------- */

  function renderBooking(booking, now) {
    var state = stateOf(booking, now);
    var item = A.createElement('li', null, 'reservation reservation-' + state);
    item.appendChild(A.createElement('h3', A.formatDate(booking.start), 'reservation-date'));
    item.appendChild(A.createElement(
      'p',
      A.formatTime(booking.start) + ' – ' + A.formatTime(booking.end) + ' (heure de Paris)',
      'reservation-heures'
    ));
    var stateLine = A.createElement('p', 'État : ', 'reservation-etat');
    stateLine.appendChild(A.createElement('strong', STATE_LABELS[state], 'etat etat-' + state));
    item.appendChild(stateLine);

    var resourceList = A.createElement('ul', null, 'reservation-ressources');
    (booking.resources || []).forEach(function (resource) {
      var type = TYPE_LABELS[resource.type] || resource.type;
      resourceList.appendChild(A.createElement('li', resource.name + ' (' + type + ')'));
    });
    item.appendChild(resourceList);

    if (booking.note) {
      item.appendChild(A.createElement('p', 'Note : ' + booking.note, 'reservation-note'));
    }
    if (state === 'cancelled' && booking.cancelled_at) {
      item.appendChild(A.createElement('p', 'Annulée le ' + A.formatDateTime(booking.cancelled_at) + '.', 'aide'));
    }
    if (canCancel(booking, now)) {
      var button = A.createElement('button', TEXTS.cancelButton, 'bouton');
      button.type = 'button';
      button.addEventListener('click', function () {
        cancelBooking(booking, button);
      });
      item.appendChild(button);
    }
    return item;
  }

  function byStart(a, b) {
    var diff = new Date(a.start).getTime() - new Date(b.start).getTime();
    return diff !== 0 ? diff : a.id - b.id;
  }

  function render() {
    var now = Date.now();
    A.clearElement(upcomingList);
    A.clearElement(historyList);
    var upcoming = [];
    var history = [];
    bookings.forEach(function (booking) {
      (isUpcoming(stateOf(booking, now)) ? upcoming : history).push(booking);
    });
    upcoming.sort(byStart);
    // Historique : la plus récente d'abord.
    history.sort(function (a, b) { return byStart(b, a); });
    upcoming.forEach(function (booking) {
      upcomingList.appendChild(renderBooking(booking, now));
    });
    history.forEach(function (booking) {
      historyList.appendChild(renderBooking(booking, now));
    });
    upcomingEmpty.hidden = upcoming.length > 0;
    historyEmpty.hidden = history.length > 0;
    if (bookings.length === 0) {
      showStatus(TEXTS.empty);
    } else {
      showStatus(
        upcoming.length + (upcoming.length > 1 ? ' réservations à venir, ' : ' réservation à venir, ') +
        history.length + ' dans l\'historique.'
      );
    }
  }

  function clearLists() {
    A.clearElement(upcomingList);
    A.clearElement(historyList);
    upcomingEmpty.hidden = true;
    historyEmpty.hidden = true;
  }

  function errorText(error) {
    if (error && error.kind === 'session') {
      return A.MESSAGES.redirecting;
    }
    if (error && error.kind === 'network') {
      return A.MESSAGES.network;
    }
    return error && error.message ? error.message : A.MESSAGES.unexpected;
  }

  /* --- Chargement --------------------------------------------------------------- */

  /*
   * Un administrateur reçoit les réservations de tous : « Mes réservations »
   * ne garde que celles dont il est l'auteur.
   */
  function isMine(booking) {
    if (!booking.user || !currentUser) {
      return true;
    }
    return booking.user.id === currentUser.id;
  }

  function fetchPage(page, collected) {
    return A.api('/bookings?page=' + page).then(function (body) {
      var items = body && Array.isArray(body.items) ? body.items : [];
      var all = collected.concat(items);
      var total = body && typeof body.total === 'number' ? body.total : all.length;
      if (items.length === 0 || all.length >= total || page >= MAX_PAGES) {
        return all;
      }
      return fetchPage(page + 1, all);
    });
  }

  function load() {
    requestNumber += 1;
    var current = requestNumber;
    clearLists();
    showStatus(TEXTS.loading);
    return fetchPage(1, []).then(
      function (items) {
        if (current === requestNumber) {
          bookings = items.filter(isMine);
          render();
        }
      },
      function (error) {
        if (current === requestNumber) {
          bookings = [];
          clearLists();
          showStatus(errorText(error));
        }
      }
    );
  }

  /* --- Annulation ----------------------------------------------------------------- */

  function cancelBooking(booking, button) {
    var slot = slotText(booking);
    if (!window.confirm(TEXTS.cancelQuestionPrefix + slot + TEXTS.cancelQuestionSuffix)) {
      showAction(TEXTS.cancelAborted);
      return;
    }
    button.disabled = true;
    showAction(TEXTS.cancelling);
    A.api('/bookings/' + encodeURIComponent(booking.id) + '/cancel', { method: 'POST' }).then(
      function (updated) {
        if (!updated || updated.status !== 'annulee') {
          // Réponse inattendue : rien n'est présenté comme un succès.
          showAction(TEXTS.cancelFailedPrefix + A.MESSAGES.unexpected);
          load();
          return;
        }
        showAction(TEXTS.cancelledPrefix + slot + TEXTS.cancelledSuffix);
        bookings = bookings.map(function (item) {
          return item.id === updated.id ? updated : item;
        });
        render();
      },
      function (error) {
        if (error && error.kind === 'api') {
          // 404 ou 409 (déjà annulée, déjà commencée) : message de l'API,
          // puis liste rechargée pour montrer l'état réel.
          showAction(TEXTS.cancelFailedPrefix + error.message);
          load();
          return;
        }
        button.disabled = false;
        showAction(errorText(error));
      }
    );
  }

  function start() {
    showStatus(TEXTS.loading);
    A.fetchCurrentUser({ expiredOn401: false }).then(
      function (user) {
        currentUser = user;
        A.initNavigation(user, status);
        load();
      },
      function (error) {
        showStatus(errorText(error));
      }
    );
  }

  start();
})();
