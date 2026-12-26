/*
 * Écran « Nouvelle réservation » : GET /api/v1/resources, puis
 * POST /api/v1/bookings.
 *
 * Parcours : le membre coche une à dix ressources actives, choisit une date,
 * une heure de début et une heure de fin (une ou plusieurs demi-heures
 * consécutives du même jour, de 30 minutes à 14 heures, entre 08 h 00 et
 * 22 h 00, heure de Paris) et, s'il le souhaite, une note. « Vérifier la
 * réservation » affiche un résumé sans rien envoyer ; seul le bouton
 * « Confirmer la réservation » du résumé appelle POST /api/v1/bookings.
 *
 * Un conflit (409 booking_conflict) n'affiche que les noms des ressources
 * concernées, retrouvés à partir des identifiants renvoyés par l'API :
 * aucune autre information sur les autres réservations n'est montrée.
 * Le texte est toujours écrit avec textContent.
 *
 * Heure de fin (session 18, retour 10) : la liste <select id="heure-fin">
 * propose les fins de début + 30 minutes à 22 h 00 par pas de 30 minutes
 * (endChoices). Elle est reconstruite à chaque changement de l'heure de
 * début, avec début + 30 minutes par défaut (endOf). La durée est affichée
 * sous la liste et dans le résumé (durationLabel).
 *
 * Heures passées (session 16, retour 4) : pour la date choisie, la page lit
 * l'heure du serveur (champ now de GET /api/v1/availability) et rend non
 * sélectionnables (disabled) les heures de début strictement antérieures.
 * Un début égal à now reste proposé, comme l'accepte l'API. L'horloge du
 * navigateur ne sert qu'à proposer la date et l'heure par défaut ; l'API
 * reste juge et sa réponse 400 slot_in_past est affichée si elle survient.
 *
 * Résultat inconnu (session 17, retour 5) : POST /api/v1/bookings est borné
 * à CONFIRM_TIMEOUT_MS (15 secondes, AbortController de commun.js). Si
 * l'appel échoue faute de réseau ou si la réponse n'arrive pas à temps, la
 * réservation a pu être enregistrée : la page dit que le résultat est
 * inconnu et invite, avec un lien, à vérifier « Mes réservations » avant de
 * recommencer. Le résumé est masqué pour éviter un nouvel envoi direct ; une
 * seconde demande identique serait de toute façon refusée (409
 * booking_conflict) sans créer de doublon. Le chargement des ressources et
 * les autres écrans gardent le message réseau générique de commun.js.
 */
(function () {
  'use strict';

  var A = window.Atelier;

  var OPENING_MINUTES = 8 * 60;
  var LAST_START_MINUTES = 21 * 60 + 30;
  var CLOSING_MINUTES = 22 * 60;
  var SLOT_MINUTES = 30;
  var MAX_RESOURCES = 10;
  var NOTE_MAX_LENGTH = 500;
  var DAY_MS = 24 * 60 * 60 * 1000;
  var MY_BOOKINGS_PAGE = '/mes-reservations';
  // Délai maximal d'attente de la réponse à « Confirmer la réservation ».
  var CONFIRM_TIMEOUT_MS = 15000;

  var TYPE_LABELS = { salle: 'Salle', equipement: 'Équipement' };

  var TEXTS = {
    loading: 'Chargement des ressources…',
    empty: 'Aucune ressource active ne peut être réservée pour le moment.',
    ready: 'Choisissez une ou plusieurs ressources et un créneau, puis vérifiez la réservation.',
    noResource: 'Choisissez au moins une ressource.',
    tooManyResources: 'Choisissez dix ressources au plus.',
    missingDate: 'Choisissez une date.',
    invalidDate: 'Date invalide : utilisez le format JJ/MM/AAAA.',
    invalidTime: 'Choisissez une heure de début entre 08 h 00 et 21 h 30.',
    invalidEnd: 'Choisissez une heure de fin après l\'heure de début, au plus tard 22 h 00.',
    slotInPast: 'Ce créneau est déjà passé : choisissez une date ou une heure à venir.',
    dayOver: 'Plus aucune heure de début n\'est disponible à cette date : choisissez une date à venir.',
    noteTooLong: 'La note ne peut pas dépasser 500 caractères.',
    summaryReady: 'Vérifiez le résumé, puis confirmez la réservation.',
    changed: 'Vos choix ont changé : vérifiez de nouveau la réservation.',
    sending: 'Enregistrement de la réservation…',
    successPrefix: 'Réservation confirmée : ',
    conflictPrefix: 'Créneau indisponible pour : ',
    conflictSuffix: '. Aucune réservation n\'a été enregistrée. Choisissez un autre créneau ou d\'autres ressources.',
    archivedPrefix: 'Ces ressources ont été archivées et ne peuvent plus être réservées : ',
    notFoundPrefix: 'Ces ressources n\'existent plus : ',
    nothingSaved: '. Aucune réservation n\'a été enregistrée.',
    failedPrefix: 'La réservation n\'a pas été enregistrée : ',
    unknownResult: 'Résultat inconnu : la réponse du serveur n\'est pas arrivée et la réservation a pu être enregistrée. Vérifiez « Mes réservations » avant de recommencer. ',
    unknownLink: 'Vérifier Mes réservations',
    noNote: 'Aucune note'
  };

  var form = document.getElementById('formulaire-reservation');
  var choiceList = document.getElementById('liste-choix');
  var dateInput = document.getElementById('date-reservation');
  var startSelect = document.getElementById('heure-debut');
  var endSelect = document.getElementById('heure-fin');
  var durationOutput = document.getElementById('duree');
  var noteInput = document.getElementById('note-reservation');
  var summary = document.getElementById('resume');
  var summaryResources = document.getElementById('resume-ressources');
  var summaryDate = document.getElementById('resume-date');
  var summaryTimes = document.getElementById('resume-heures');
  var summaryDuration = document.getElementById('resume-duree');
  var summaryNote = document.getElementById('resume-note');
  var confirmButton = document.getElementById('bouton-confirmer');
  var editButton = document.getElementById('bouton-modifier');
  var status = document.getElementById('etat');
  var success = document.getElementById('succes');

  // Ressources actives chargées, par identifiant.
  var resourcesById = {};
  // Demande vérifiée et affichée dans le résumé (null sinon).
  var pending = null;
  var sending = false;
  // Heure du serveur, 'AAAA-MM-JJTHH:MM:SS' à Paris (null tant qu'inconnue).
  var serverNow = null;
  // Seule la dernière lecture de l'heure du serveur est appliquée.
  var nowRequestNumber = 0;
  // Heure de début (minutes) pour laquelle les fins proposées ont été calculées.
  var endsStartMinutes = null;

  function showStatus(text) {
    A.setText(status, text);
  }

  function pad(number) {
    return number < 10 ? '0' + number : String(number);
  }

  /* --- Heures et dates --------------------------------------------------- */

  /* 'HH:MM' -> minutes depuis minuit, ou null hors créneaux de début. */
  function parseStart(value) {
    var match = /^(\d{2}):(\d{2})$/.exec(value || '');
    if (!match) {
      return null;
    }
    var minutes = Number(match[1]) * 60 + Number(match[2]);
    if (minutes < OPENING_MINUTES || minutes > LAST_START_MINUTES || minutes % SLOT_MINUTES !== 0) {
      return null;
    }
    return minutes;
  }

  function minutesToValue(minutes) {
    return pad(Math.floor(minutes / 60)) + ':' + pad(minutes % 60);
  }

  function minutesToLabel(minutes) {
    return pad(Math.floor(minutes / 60)) + ' h ' + pad(minutes % 60);
  }

  /* Fin proposée par défaut : début + 30 minutes ('21:30' -> '22:00'). */
  function endOf(startMinutes) {
    return startMinutes + SLOT_MINUTES;
  }

  /*
   * Fins possibles (minutes) pour un début : de début + 30 minutes à
   * 22 h 00 par pas de 30 minutes (08:00 -> 08:30 … 22:00, 21:30 -> 22:00).
   */
  function endChoices(startMinutes) {
    var ends = [];
    for (var minutes = endOf(startMinutes); minutes <= CLOSING_MINUTES; minutes += SLOT_MINUTES) {
      ends.push(minutes);
    }
    return ends;
  }

  /* 'HH:MM' -> minutes si c'est une fin possible pour ce début, sinon null. */
  function parseEnd(value, startMinutes) {
    var match = /^(\d{2}):(\d{2})$/.exec(value || '');
    if (!match || startMinutes === null) {
      return null;
    }
    var minutes = Number(match[1]) * 60 + Number(match[2]);
    return endChoices(startMinutes).indexOf(minutes) === -1 ? null : minutes;
  }

  /* Durée lisible : 30 -> '30 min', 60 -> '1 h', 90 -> '1 h 30', 840 -> '14 h'. */
  function durationLabel(minutes) {
    var hours = Math.floor(minutes / 60);
    var rest = minutes % 60;
    if (hours === 0) {
      return rest + ' min';
    }
    return rest === 0 ? hours + ' h' : hours + ' h ' + pad(rest);
  }

  /* Remplit la liste des fins pour ce début ; début + 30 minutes choisi. */
  function renderEndOptions(startMinutes) {
    A.clearElement(endSelect);
    endChoices(startMinutes).forEach(function (minutes) {
      var option = A.createElement('option', minutesToLabel(minutes));
      option.value = minutesToValue(minutes);
      endSelect.appendChild(option);
    });
    endSelect.value = minutesToValue(endOf(startMinutes));
    endsStartMinutes = startMinutes;
  }

  function parseDay(value) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value || '');
    if (!match) {
      return null;
    }
    var year = Number(match[1]);
    var month = Number(match[2]);
    var day = Number(match[3]);
    var time = Date.UTC(year, month - 1, day);
    var check = new Date(time);
    if (check.getUTCFullYear() !== year || check.getUTCMonth() !== month - 1 || check.getUTCDate() !== day) {
      return null;
    }
    return time;
  }

  function dayString(time) {
    var date = new Date(time);
    return date.getUTCFullYear() + '-' + pad(date.getUTCMonth() + 1) + '-' + pad(date.getUTCDate());
  }

  /* « lundi 3 juin 2030 » pour une date AAAA-MM-JJ. */
  function dayLabel(day) {
    return A.formatDate(Date.parse(day + 'T12:00:00Z'));
  }

  /* Date et minutes actuelles à Paris, selon l'horloge du navigateur. */
  function parisNow() {
    var parts = A.parisParts(new Date());
    return {
      day: parts.year + '-' + parts.month + '-' + parts.day,
      minutes: Number(parts.hour) * 60 + Number(parts.minute)
    };
  }

  /*
   * Créneau proposé par défaut : le prochain début à venir aujourd'hui, ou
   * 08 h 00 le lendemain après 21 h 30.
   */
  function defaultSlot() {
    var now = parisNow();
    var next = Math.max(OPENING_MINUTES, Math.ceil(now.minutes / SLOT_MINUTES) * SLOT_MINUTES);
    if (next > LAST_START_MINUTES) {
      return { day: dayString(parseDay(now.day) + DAY_MS), minutes: OPENING_MINUTES };
    }
    return { day: now.day, minutes: next };
  }

  /* Début 'AAAA-MM-JJTHH:MM:SS' (heure de Paris) d'un créneau. */
  function slotStartKey(day, startMinutes) {
    return day + 'T' + minutesToValue(startMinutes) + ':00';
  }

  /* Vrai si le début est strictement antérieur à l'heure du serveur. */
  function isPastStart(day, startMinutes) {
    return serverNow !== null && slotStartKey(day, startMinutes) < serverNow;
  }

  /*
   * Pose disabled sur les heures de début passées de la date choisie. Si
   * l'heure sélectionnée est passée, la première heure à venir est choisie.
   * Renvoie vrai s'il reste au moins une heure de début proposée.
   */
  function applyPastStarts() {
    var day = parseDay(dateInput.value) === null ? null : dateInput.value;
    var options = startSelect.options;
    var firstOpen = null;
    for (var i = 0; i < options.length; i += 1) {
      var minutes = parseStart(options[i].value);
      options[i].disabled = day !== null && minutes !== null && isPastStart(day, minutes);
      if (!options[i].disabled && firstOpen === null) {
        firstOpen = options[i];
      }
    }
    var selected = startSelect.options[startSelect.selectedIndex];
    if (selected && selected.disabled && firstOpen) {
      startSelect.value = firstOpen.value;
    }
    updateEnd();
    return firstOpen !== null;
  }

  /* Lit now de GET /api/v1/availability pour la date choisie. */
  function refreshServerNow() {
    var day = dateInput.value;
    nowRequestNumber += 1;
    var current = nowRequestNumber;
    if (parseDay(day) === null) {
      applyPastStarts();
      return Promise.resolve();
    }
    var params = new URLSearchParams();
    params.set('start', day + 'T' + minutesToValue(OPENING_MINUTES));
    params.set('end', day + 'T' + minutesToValue(LAST_START_MINUTES + SLOT_MINUTES));
    return A.api('/availability?' + params.toString()).then(
      function (body) {
        if (current !== nowRequestNumber) {
          return;
        }
        var now = A.parisDateTimeKey(body && body.now);
        if (now !== null) {
          serverNow = now;
          dateInput.min = now.slice(0, 10);
        }
        if (!applyPastStarts()) {
          showStatus(TEXTS.dayOver);
        } else if (status.textContent === TEXTS.dayOver) {
          showStatus(TEXTS.ready);
        }
      },
      function () {
        // Sans heure du serveur, les heures restent proposées : l'API
        // refusera un créneau passé (400 slot_in_past), message affiché.
        if (current === nowRequestNumber) {
          applyPastStarts();
        }
      }
    );
  }

  /*
   * Met à jour la liste des fins si l'heure de début a changé (la fin
   * revient alors à début + 30 minutes), puis la durée affichée.
   */
  function updateEnd() {
    var startMinutes = parseStart(startSelect.value);
    if (startMinutes !== null && startMinutes !== endsStartMinutes) {
      renderEndOptions(startMinutes);
    }
    var endMinutes = parseEnd(endSelect.value, startMinutes);
    A.setText(durationOutput, endMinutes === null ? '—' : durationLabel(endMinutes - startMinutes));
  }

  /* --- Ressources --------------------------------------------------------- */

  function selectedIds() {
    var boxes = choiceList.querySelectorAll('input[type="checkbox"]');
    var ids = [];
    for (var i = 0; i < boxes.length; i += 1) {
      if (boxes[i].checked) {
        ids.push(Number(boxes[i].value));
      }
    }
    return ids;
  }

  function resourceLabel(resource) {
    var type = TYPE_LABELS[resource.type] || resource.type;
    return resource.name + ' (' + type + ')';
  }

  function nameOf(id) {
    var resource = resourcesById[id];
    return resource ? resource.name : 'ressource n° ' + id;
  }

  function namesOf(ids) {
    return ids.map(nameOf).join(', ');
  }

  function renderChoices(resources) {
    A.clearElement(choiceList);
    resourcesById = {};
    resources.forEach(function (resource) {
      resourcesById[resource.id] = resource;
      var item = A.createElement('li', null, 'choix');
      var box = document.createElement('input');
      box.type = 'checkbox';
      box.id = 'ressource-' + resource.id;
      box.name = 'ressources';
      box.value = String(resource.id);
      var label = A.createElement('label', resourceLabel(resource));
      label.htmlFor = box.id;
      item.appendChild(box);
      item.appendChild(label);
      choiceList.appendChild(item);
    });
  }

  function loadResources(keepStatus) {
    if (!keepStatus) {
      showStatus(TEXTS.loading);
    }
    return A.api('/resources').then(
      function (body) {
        var resources = body && Array.isArray(body.resources) ? body.resources : [];
        var active = resources.filter(function (resource) {
          return resource.status === 'active';
        });
        renderChoices(active);
        if (!keepStatus) {
          showStatus(active.length === 0 ? TEXTS.empty : TEXTS.ready);
        }
      },
      function (error) {
        if (!keepStatus) {
          showError(error);
        }
      }
    );
  }

  /* --- Vérification et résumé -------------------------------------------- */

  /* Lit et contrôle le formulaire ; renvoie {error} ou la demande. */
  function readForm() {
    var ids = selectedIds();
    if (ids.length === 0) {
      return { error: TEXTS.noResource };
    }
    if (ids.length > MAX_RESOURCES) {
      return { error: TEXTS.tooManyResources };
    }
    var day = dateInput.value;
    if (!day) {
      return { error: TEXTS.missingDate };
    }
    if (parseDay(day) === null) {
      return { error: TEXTS.invalidDate };
    }
    var startMinutes = parseStart(startSelect.value);
    if (startMinutes === null) {
      return { error: TEXTS.invalidTime };
    }
    if (isPastStart(day, startMinutes)) {
      return { error: TEXTS.slotInPast };
    }
    var note = noteInput.value;
    if (note.length > NOTE_MAX_LENGTH) {
      return { error: TEXTS.noteTooLong };
    }
    var endMinutes = parseEnd(endSelect.value, startMinutes);
    if (endMinutes === null) {
      return { error: TEXTS.invalidEnd };
    }
    return {
      resourceIds: ids,
      day: day,
      startMinutes: startMinutes,
      endMinutes: endMinutes,
      note: note.trim() === '' ? null : note,
      body: {
        resource_ids: ids,
        // Heures locales de Paris, sans décalage : l'API les lit en Europe/Paris.
        start: day + 'T' + minutesToValue(startMinutes),
        end: day + 'T' + minutesToValue(endMinutes),
        note: note.trim() === '' ? null : note
      }
    };
  }

  function slotText(request) {
    return 'de ' + minutesToLabel(request.startMinutes) + ' à ' + minutesToLabel(request.endMinutes);
  }

  function showSummary(request) {
    pending = request;
    A.clearElement(summaryResources);
    request.resourceIds.forEach(function (id) {
      var resource = resourcesById[id];
      summaryResources.appendChild(A.createElement('li', resource ? resourceLabel(resource) : nameOf(id)));
    });
    A.setText(summaryDate, dayLabel(request.day));
    A.setText(summaryTimes, slotText(request) + ' (heure de Paris)');
    A.setText(summaryDuration, durationLabel(request.endMinutes - request.startMinutes));
    A.setText(summaryNote, request.note === null ? TEXTS.noNote : request.note);
    summary.hidden = false;
    confirmButton.disabled = false;
    showStatus(TEXTS.summaryReady);
    summary.focus();
  }

  function hideSummary() {
    pending = null;
    summary.hidden = true;
  }

  /* --- Envoi -------------------------------------------------------------- */

  function idsFromDetails(error) {
    var details = error && error.details;
    if (details && Array.isArray(details.resource_ids)) {
      return details.resource_ids;
    }
    return [];
  }

  function showError(error) {
    if (error && error.kind === 'session') {
      showStatus(A.MESSAGES.redirecting);
    } else if (error && error.kind === 'network') {
      showStatus(A.MESSAGES.network);
    } else {
      showStatus(error && error.message ? error.message : A.MESSAGES.unexpected);
    }
  }

  function showSendError(error) {
    var ids = idsFromDetails(error);
    if (error && error.kind === 'api' && error.code === 'booking_conflict' && ids.length) {
      showStatus(TEXTS.conflictPrefix + namesOf(ids) + TEXTS.conflictSuffix);
      return;
    }
    if (error && error.kind === 'api' && error.code === 'resource_archived' && ids.length) {
      showStatus(TEXTS.archivedPrefix + namesOf(ids) + TEXTS.nothingSaved);
      loadResources(true);
      return;
    }
    if (error && error.kind === 'api' && error.code === 'resource_not_found' && ids.length) {
      showStatus(TEXTS.notFoundPrefix + namesOf(ids) + TEXTS.nothingSaved);
      loadResources(true);
      return;
    }
    if (error && error.kind === 'api') {
      showStatus(TEXTS.failedPrefix + (error.message || A.MESSAGES.unexpected));
      if (error.code === 'slot_in_past') {
        // Message de l'API conservé ; les heures passées sont mises à jour.
        refreshServerNow();
      }
      return;
    }
    showError(error);
  }

  /*
   * Échec réseau ou délai dépassé pendant l'envoi : le serveur a pu
   * enregistrer la réservation. La zone d'état (aria-live) affiche le texte
   * dédié suivi d'un lien vers « Mes réservations » ; le résumé est masqué.
   */
  function showUnknownResult() {
    hideSummary();
    showStatus(TEXTS.unknownResult);
    var link = A.createElement('a', TEXTS.unknownLink);
    link.href = MY_BOOKINGS_PAGE;
    status.appendChild(link);
  }

  function showSuccess(booking, request) {
    var names = booking && Array.isArray(booking.resources)
      ? booking.resources.map(function (resource) { return resource.name; }).join(', ')
      : namesOf(request.resourceIds);
    showStatus(
      TEXTS.successPrefix + names + ', le ' + dayLabel(request.day) + ' ' + slotText(request) + '.'
    );
    success.hidden = false;
    var boxes = choiceList.querySelectorAll('input[type="checkbox"]');
    for (var i = 0; i < boxes.length; i += 1) {
      boxes[i].checked = false;
    }
    noteInput.value = '';
    var link = success.querySelector('a');
    if (link) {
      link.focus();
    }
  }

  function confirmBooking() {
    if (!pending || sending) {
      return;
    }
    var request = pending;
    sending = true;
    confirmButton.disabled = true;
    editButton.disabled = true;
    showStatus(TEXTS.sending);
    A.api('/bookings', { method: 'POST', body: request.body, timeoutMs: CONFIRM_TIMEOUT_MS }).then(
      function (booking) {
        sending = false;
        editButton.disabled = false;
        hideSummary();
        showSuccess(booking, request);
      },
      function (error) {
        sending = false;
        editButton.disabled = false;
        confirmButton.disabled = false;
        if (error && error.kind === 'network') {
          // Pas de réponse : résultat inconnu, jamais le message générique.
          showUnknownResult();
          return;
        }
        if (error && error.kind === 'api') {
          // La demande refusée n'est pas renvoyée telle quelle.
          hideSummary();
        }
        showSendError(error);
      }
    );
  }

  /* --- Événements --------------------------------------------------------- */

  form.addEventListener('submit', function (event) {
    // Le formulaire n'envoie jamais rien : il prépare le résumé.
    event.preventDefault();
    if (sending) {
      return;
    }
    success.hidden = true;
    var request = readForm();
    if (request.error) {
      hideSummary();
      showStatus(request.error);
      return;
    }
    showSummary(request);
  });

  function onChange() {
    updateEnd();
    if (pending && !sending) {
      hideSummary();
      showStatus(TEXTS.changed);
    }
  }

  form.addEventListener('input', onChange);
  form.addEventListener('change', onChange);
  dateInput.addEventListener('change', refreshServerNow);

  confirmButton.addEventListener('click', confirmBooking);

  editButton.addEventListener('click', function () {
    if (sending) {
      return;
    }
    hideSummary();
    showStatus(TEXTS.ready);
    var first = choiceList.querySelector('input[type="checkbox"]');
    (first || dateInput).focus();
  });

  function start() {
    showStatus(TEXTS.loading);
    updateEnd();
    A.fetchCurrentUser({ expiredOn401: false }).then(
      function (user) {
        A.initNavigation(user, status);
        var slot = defaultSlot();
        dateInput.min = parisNow().day;
        dateInput.value = slot.day;
        startSelect.value = minutesToValue(slot.minutes);
        updateEnd();
        loadResources(false).then(refreshServerNow);
      },
      showError
    );
  }

  start();
})();
