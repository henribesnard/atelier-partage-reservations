/*
 * Écran de disponibilité : GET /api/v1/availability.
 *
 * Filtres : type (salle, equipement ou tous) et période (dates de début et
 * de fin, 31 jours au plus). Pour chaque ressource et chaque jour, la page
 * liste les demi-heures de 08 h 00 à 22 h 00 (heure de Paris) avec le texte
 * « Libre », « Occupé » ou « Passé ». L'API ne renvoie que les bornes des
 * intervalles occupés : aucun nom de réservant ni aucune note n'est affiché.
 *
 * Un créneau est « Passé » quand son début est strictement antérieur à
 * l'heure du serveur (champ now de la réponse), qu'il soit occupé ou non.
 * L'horloge du navigateur ne sert qu'à proposer la date par défaut.
 */
(function () {
  'use strict';

  var A = window.Atelier;

  var OPENING_HOUR = 8;
  var CLOSING_HOUR = 22;
  var SLOT_MINUTES = 30;
  var SLOT_MS = SLOT_MINUTES * 60 * 1000;
  var DAY_MS = 24 * 60 * 60 * 1000;
  var MAX_DAYS = 31;

  var FREE = 'Libre';
  var BUSY = 'Occupé';
  var PAST = 'Passé';
  var STATE_CLASSES = {};
  STATE_CLASSES[FREE] = 'creneau creneau-libre';
  STATE_CLASSES[BUSY] = 'creneau creneau-occupe';
  STATE_CLASSES[PAST] = 'creneau creneau-passe';
  var TYPE_LABELS = { salle: 'Salle', equipement: 'Équipement' };

  var TEXTS = {
    loading: 'Chargement des disponibilités…',
    empty: 'Aucune ressource ne correspond à ces critères.',
    missingDates: 'Choisissez une date de début et une date de fin.',
    invalidDate: 'Date invalide : utilisez le format JJ/MM/AAAA.',
    endBeforeStart: 'La date de fin doit être égale ou postérieure à la date de début.',
    periodTooLong: 'La période consultée ne peut pas dépasser 31 jours.',
    referencePrefix: 'Heure de référence du serveur : ',
    referenceSuffix: ' (heure de Paris). Les créneaux déjà commencés sont indiqués « Passé ».'
  };

  var form = document.getElementById('filtres');
  var typeSelect = document.getElementById('filtre-type');
  var startInput = document.getElementById('filtre-debut');
  var endInput = document.getElementById('filtre-fin');
  var status = document.getElementById('etat');
  var periodText = document.getElementById('periode');
  var referenceText = document.getElementById('heure-reference');
  var list = document.getElementById('liste-ressources');

  // Seule la dernière demande lancée est affichée.
  var requestNumber = 0;

  function showStatus(text) {
    A.setText(status, text);
  }

  function clearResults() {
    A.clearElement(list);
    A.setText(periodText, '');
    A.setText(referenceText, '');
  }

  /* --- Dates du calendrier (AAAA-MM-JJ), sans fuseau ------------------ */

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

  function pad(number) {
    return number < 10 ? '0' + number : String(number);
  }

  function dayString(time) {
    var date = new Date(time);
    return date.getUTCFullYear() + '-' + pad(date.getUTCMonth() + 1) + '-' + pad(date.getUTCDate());
  }

  /* Jours de start à end inclus, au format AAAA-MM-JJ. */
  function daysBetween(startTime, endTime) {
    var days = [];
    for (var time = startTime; time <= endTime; time += DAY_MS) {
      days.push(dayString(time));
    }
    return days;
  }

  /* Contrôle des filtres ; renvoie un message d'erreur ou null. */
  function checkPeriod(startValue, endValue) {
    if (!startValue || !endValue) {
      return TEXTS.missingDates;
    }
    var startTime = parseDay(startValue);
    var endTime = parseDay(endValue);
    if (startTime === null || endTime === null) {
      return TEXTS.invalidDate;
    }
    if (endTime < startTime) {
      return TEXTS.endBeforeStart;
    }
    if ((endTime - startTime) / DAY_MS + 1 > MAX_DAYS) {
      return TEXTS.periodTooLong;
    }
    return null;
  }

  /* --- Créneaux -------------------------------------------------------- */

  /* Demi-heures du jour : [{key: 'AAAA-MM-JJTHH:MM', start: '08 h 00', end: '08 h 30'}]. */
  function slotsOfDay(day) {
    var slots = [];
    for (var minutes = OPENING_HOUR * 60; minutes < CLOSING_HOUR * 60; minutes += SLOT_MINUTES) {
      var next = minutes + SLOT_MINUTES;
      slots.push({
        key: day + 'T' + pad(Math.floor(minutes / 60)) + ':' + pad(minutes % 60),
        start: pad(Math.floor(minutes / 60)) + ' h ' + pad(minutes % 60),
        end: pad(Math.floor(next / 60)) + ' h ' + pad(next % 60)
      });
    }
    return slots;
  }

  function parisKey(time) {
    var parts = A.parisParts(new Date(time));
    return parts.year + '-' + parts.month + '-' + parts.day + 'T' + parts.hour + ':' + parts.minute;
  }

  /*
   * Demi-heures (heure de Paris) touchées par les intervalles occupés.
   * Les décalages de Paris sont des heures entières : une demi-heure UTC
   * est aussi une demi-heure à Paris.
   */
  function busySlotKeys(busy) {
    var keys = {};
    (busy || []).forEach(function (interval) {
      var start = new Date(interval.start).getTime();
      var end = new Date(interval.end).getTime();
      if (isNaN(start) || isNaN(end)) {
        return;
      }
      for (var time = Math.floor(start / SLOT_MS) * SLOT_MS; time < end; time += SLOT_MS) {
        keys[parisKey(time)] = true;
      }
    });
    return keys;
  }

  /*
   * État d'un créneau. slotStart et now sont des dates et heures de Paris
   * au format 'AAAA-MM-JJTHH:MM:SS' (now : heure du serveur, null si la
   * réponse ne la donne pas). Le passé l'emporte sur l'occupation ; un
   * créneau qui commence exactement à now reste réservable.
   */
  function slotState(slotStart, isBusy, now) {
    if (now !== null && slotStart < now) {
      return PAST;
    }
    return isBusy ? BUSY : FREE;
  }

  function plural(count, singular, pluralText) {
    return count + ' ' + (count > 1 ? pluralText : singular);
  }

  /* --- Affichage (listes, jamais de tableau horizontal) ---------------- */

  function renderDay(day, busyKeys, now, open) {
    var slots = slotsOfDay(day);
    var counts = {};
    counts[FREE] = 0;
    counts[BUSY] = 0;
    counts[PAST] = 0;
    slots.forEach(function (slot) {
      slot.state = slotState(slot.key + ':00', Boolean(busyKeys[slot.key]), now);
      counts[slot.state] += 1;
    });
    var dayText = ' — ' + plural(counts[FREE], 'libre', 'libres') + ', '
      + plural(counts[BUSY], 'occupé', 'occupés');
    if (counts[PAST] > 0) {
      dayText += ', ' + plural(counts[PAST], 'passé', 'passés');
    }

    var item = A.createElement('li', null, 'jour');
    var details = A.createElement('details');
    details.open = open;
    var summary = A.createElement('summary');
    summary.appendChild(A.createElement('span', A.formatDate(Date.parse(day + 'T12:00:00Z')), 'jour-date'));
    summary.appendChild(A.createElement('span', dayText, 'jour-resume'));
    details.appendChild(summary);

    var slotList = A.createElement('ul', null, 'creneaux');
    slots.forEach(function (slot) {
      var slotItem = A.createElement('li', null, STATE_CLASSES[slot.state]);
      slotItem.appendChild(A.createElement('span', slot.start + ' – ' + slot.end, 'creneau-heure'));
      slotItem.appendChild(A.createElement('span', slot.state, 'creneau-etat'));
      slotList.appendChild(slotItem);
    });
    details.appendChild(slotList);
    item.appendChild(details);
    return item;
  }

  function renderResource(resource, days, now) {
    var busyKeys = busySlotKeys(resource.busy);
    var item = A.createElement('li', null, 'ressource');
    item.appendChild(A.createElement('h2', resource.name, 'ressource-nom'));
    item.appendChild(A.createElement('p', TYPE_LABELS[resource.type] || resource.type, 'ressource-type'));
    var dayList = A.createElement('ul', null, 'jours');
    days.forEach(function (day) {
      dayList.appendChild(renderDay(day, busyKeys, now, days.length === 1));
    });
    item.appendChild(dayList);
    return item;
  }

  function render(body, days) {
    clearResults();
    var resources = body && Array.isArray(body.resources) ? body.resources : [];
    if (resources.length === 0) {
      showStatus(TEXTS.empty);
      return;
    }
    A.setText(periodText, 'Période : du ' + A.formatDateTime(body.start) + ' au ' + A.formatDateTime(body.end) + '.');
    // Heure de référence : celle du serveur, jamais celle du navigateur.
    var now = A.parisDateTimeKey(body.now);
    if (now !== null) {
      A.setText(referenceText, TEXTS.referencePrefix + A.formatDateTime(body.now) + TEXTS.referenceSuffix);
    }
    resources.forEach(function (resource) {
      list.appendChild(renderResource(resource, days, now));
    });
    showStatus(resources.length + (resources.length > 1 ? ' ressources affichées.' : ' ressource affichée.'));
  }

  function showError(error) {
    clearResults();
    if (error && error.kind === 'session') {
      showStatus(A.MESSAGES.redirecting);
    } else if (error && error.kind === 'network') {
      showStatus(A.MESSAGES.network);
    } else {
      showStatus(error && error.message ? error.message : A.MESSAGES.unexpected);
    }
  }

  /* --- Chargement ------------------------------------------------------ */

  function load() {
    var startValue = startInput.value;
    var endValue = endInput.value;
    var problem = checkPeriod(startValue, endValue);
    if (problem) {
      requestNumber += 1;
      clearResults();
      showStatus(problem);
      return;
    }

    var params = new URLSearchParams();
    // Heures locales de Paris, sans décalage : l'API les lit en Europe/Paris.
    params.set('start', startValue + 'T' + pad(OPENING_HOUR) + ':00');
    params.set('end', endValue + 'T' + pad(CLOSING_HOUR) + ':00');
    if (typeSelect.value === 'salle' || typeSelect.value === 'equipement') {
      params.set('type', typeSelect.value);
    }
    var days = daysBetween(parseDay(startValue), parseDay(endValue));

    requestNumber += 1;
    var current = requestNumber;
    clearResults();
    showStatus(TEXTS.loading);
    A.api('/availability?' + params.toString()).then(
      function (body) {
        if (current === requestNumber) {
          render(body, days);
        }
      },
      function (error) {
        if (current === requestNumber) {
          showError(error);
        }
      }
    );
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    load();
  });

  function start() {
    showStatus(TEXTS.loading);
    // Visiteur sans session : retour à /connexion (sans message d'expiration).
    A.fetchCurrentUser({ expiredOn401: false }).then(
      function (user) {
        A.initNavigation(user, status);
        var today = A.todayInParis();
        startInput.value = today;
        endInput.value = today;
        load();
      },
      showError
    );
  }

  start();
})();
