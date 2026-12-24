/*
 * Écran « Administration » (session 10).
 *
 * - Droits : GET /api/v1/auth/me. Si le rôle n'est pas « administrateur »,
 *   la page affiche « Accès réservé aux administrateurs » et n'appelle
 *   aucune autre route : la zone d'administration reste masquée et vide.
 *   Masquer la zone n'est pas une protection : l'API refuse elle-même
 *   (403) chaque route d'administration à un membre.
 * - Réservations : GET /api/v1/bookings (toutes celles de l'atelier pour un
 *   administrateur), filtres resource_id, start/end (31 jours au plus) et
 *   status, 100 par page (paramètre page). Chaque réservation confirmée
 *   propose « Annuler la réservation » ; la boîte de confirmation envoie
 *   POST /api/v1/bookings/{id}/cancel et le résultat de l'API (succès ou
 *   message d'erreur, 409 compris) est affiché tel quel.
 * - Ressources : GET /api/v1/resources?include_archived=true, création par
 *   POST /api/v1/resources, archivage par POST /api/v1/resources/{id}/archive,
 *   appelé seulement par le bouton « Confirmer l'archivage » de la boîte de
 *   confirmation qui nomme la ressource.
 * - Boîtes de confirmation : élément <dialog> ouvert avec showModal (focus
 *   déplacé dans la boîte, Échap pour fermer) ; le focus revient ensuite au
 *   bouton qui l'a ouverte.
 * Le texte est toujours écrit avec textContent.
 */
(function () {
  'use strict';

  var A = window.Atelier;

  var PAGE_SIZE = 100;
  var MAX_DAYS = 31;
  var DAY_MS = 24 * 60 * 60 * 1000;
  var OPENING_HOUR = '08:00';
  var CLOSING_HOUR = '22:00';

  var TYPE_LABELS = { salle: 'Salle', equipement: 'Équipement' };
  var RESOURCE_STATUS_LABELS = { active: 'Active', archivee: 'Archivée' };
  var STATE_LABELS = {
    confirmed: 'Confirmée',
    ongoing: 'En cours',
    finished: 'Terminée',
    cancelled: 'Annulée'
  };
  var FIELD_LABELS = {
    'body.type': 'Type',
    'body.name': 'Nom',
    'body.description': 'Description',
    'body.capacity': 'Capacité',
    'body.usage_info': 'Informations d\'usage'
  };

  var TEXTS = {
    checking: 'Vérification de vos droits…',
    forbidden: 'Accès réservé aux administrateurs.',
    ready: 'Espace d\'administration prêt.',
    loadingBookings: 'Chargement des réservations…',
    emptyBookings: 'Aucune réservation ne correspond à ces filtres.',
    missingDate: 'Indiquez les deux dates de la période, ou laissez-les toutes deux vides.',
    invalidDate: 'Date invalide : utilisez le sélecteur de date.',
    endBeforeStart: 'La date de fin doit être égale ou postérieure à la date de début.',
    periodTooLong: 'La période consultée ne peut pas dépasser 31 jours.',
    cancelButton: 'Annuler la réservation',
    cancelQuestionPrefix: 'Réservation de ',
    cancelQuestionSuffix: '. L\'annulation libère le créneau ; la réservation reste dans l\'historique.',
    cancelAborted: 'Annulation abandonnée : la réservation est conservée.',
    cancelling: 'Annulation en cours…',
    cancelledPrefix: 'Réservation annulée : ',
    cancelFailedPrefix: 'Annulation impossible : ',
    loadingResources: 'Chargement des ressources…',
    emptyResources: 'Aucune ressource pour le moment.',
    archiveButton: 'Archiver',
    historyButton: 'Voir ses réservations',
    archiveTitlePrefix: 'Archiver « ',
    archiveTitleSuffix: ' » ?',
    archiveQuestionPrefix: 'La ressource « ',
    archiveQuestionSuffix: ' » ne pourra plus être réservée. Ses réservations restent consultables dans l\'historique. L\'archivage ne peut pas être défait dans cette version.',
    archiveAborted: 'Archivage abandonné : la ressource reste active.',
    archiving: 'Archivage en cours…',
    archivedPrefix: 'Ressource archivée : ',
    archiveFailedPrefix: 'Archivage impossible : ',
    nameRequired: 'Le nom est obligatoire.',
    capacityInvalid: 'La capacité doit être un nombre entier supérieur ou égal à 1, ou rester vide.',
    creating: 'Création en cours…',
    createdPrefix: 'Ressource créée : ',
    createFailedPrefix: 'Création impossible : ',
    fieldsPrefix: ' Champs concernés : '
  };

  var status = document.getElementById('etat');
  var forbiddenNotice = document.getElementById('acces-refuse');
  var adminZone = document.getElementById('zone-administration');
  var adminLink = document.getElementById('lien-administration');

  var filterForm = document.getElementById('filtres-reservations');
  var resourceFilter = document.getElementById('filtre-ressource');
  var startInput = document.getElementById('filtre-debut');
  var endInput = document.getElementById('filtre-fin');
  var stateFilter = document.getElementById('filtre-etat');
  var bookingsStatus = document.getElementById('etat-reservations');
  var bookingsMessage = document.getElementById('message-reservations');
  var bookingList = document.getElementById('liste-reservations');
  var previousButton = document.getElementById('page-precedente');
  var nextButton = document.getElementById('page-suivante');
  var paginationInfo = document.getElementById('pagination-info');
  var bookingsTitle = document.getElementById('titre-reservations');

  var resourceForm = document.getElementById('formulaire-ressource');
  var typeInput = document.getElementById('ressource-type');
  var nameInput = document.getElementById('ressource-nom');
  var descriptionInput = document.getElementById('ressource-description');
  var capacityInput = document.getElementById('ressource-capacite');
  var usageField = document.getElementById('champ-usage');
  var usageInput = document.getElementById('ressource-usage');
  var createButton = document.getElementById('creer-ressource');
  var createMessage = document.getElementById('message-creation');

  var resourcesStatus = document.getElementById('etat-ressources');
  var resourcesMessage = document.getElementById('message-ressources');
  var resourceList = document.getElementById('liste-ressources-admin');

  var cancelDialog = document.getElementById('dialogue-annulation');
  var cancelDialogText = document.getElementById('dialogue-annulation-texte');
  var confirmCancelButton = document.getElementById('confirmer-annulation');
  var abortCancelButton = document.getElementById('abandon-annulation');

  var archiveDialog = document.getElementById('dialogue-archivage');
  var archiveDialogTitle = document.getElementById('dialogue-archivage-titre');
  var archiveDialogText = document.getElementById('dialogue-archivage-texte');
  var confirmArchiveButton = document.getElementById('confirmer-archivage');
  var abortArchiveButton = document.getElementById('abandon-archivage');

  var resources = [];
  var resourcesById = {};
  var appliedFilters = { resourceId: '', start: '', end: '', status: '' };
  var currentPage = 1;
  var bookingsRequest = 0;
  var resourcesRequest = 0;
  var pendingBooking = null;
  var pendingResource = null;
  var openerButton = null;

  /* --- Messages ------------------------------------------------------------- */

  function errorText(error) {
    if (error && error.kind === 'session') {
      return A.MESSAGES.redirecting;
    }
    if (error && error.kind === 'network') {
      return A.MESSAGES.network;
    }
    return error && error.message ? error.message : A.MESSAGES.unexpected;
  }

  /* Rôle retiré en cours de session : l'API répond 403, la page se referme. */
  function isForbidden(error) {
    return Boolean(error && error.kind === 'api' && error.status === 403);
  }

  function showForbidden() {
    adminZone.hidden = true;
    A.clearElement(bookingList);
    A.clearElement(resourceList);
    resetResourceFilter([]);
    forbiddenNotice.hidden = false;
    A.setText(status, TEXTS.forbidden);
  }

  /* --- Boîtes de confirmation ----------------------------------------------- */

  function openDialog(dialog, focusTarget, opener) {
    openerButton = opener || null;
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else {
      dialog.setAttribute('open', '');
    }
    focusTarget.focus();
  }

  function closeDialog(dialog) {
    if (typeof dialog.close === 'function' && dialog.open) {
      dialog.close();
    } else {
      dialog.removeAttribute('open');
    }
    if (openerButton && document.body.contains(openerButton)) {
      openerButton.focus();
    }
    openerButton = null;
  }

  /*
   * Échap ferme la boîte (événement « cancel » de <dialog>, ou touche
   * interceptée si showModal n'existe pas) ; onAbort explique l'abandon.
   */
  function watchDialog(dialog, onAbort) {
    dialog.addEventListener('cancel', function (event) {
      event.preventDefault();
      onAbort();
    });
    dialog.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' || event.key === 'Esc') {
        event.preventDefault();
        onAbort();
      }
    });
  }

  /* --- Ressources --------------------------------------------------------- */

  function resourceLabel(resource) {
    var label = resource.name + ' (' + (TYPE_LABELS[resource.type] || resource.type);
    if (resource.status === 'archivee') {
      label += ', archivée';
    }
    return label + ')';
  }

  function resetResourceFilter(list) {
    var selected = resourceFilter.value;
    while (resourceFilter.options.length > 1) {
      resourceFilter.remove(1);
    }
    list.forEach(function (resource) {
      var option = A.createElement('option', resourceLabel(resource));
      option.value = String(resource.id);
      resourceFilter.appendChild(option);
    });
    resourceFilter.value = selected;
    if (resourceFilter.value !== selected) {
      resourceFilter.value = '';
    }
  }

  function renderResource(resource) {
    var item = A.createElement('li', null, 'reservation ressource-admin');
    item.appendChild(A.createElement('h3', resource.name, 'reservation-date'));
    item.appendChild(A.createElement(
      'p',
      (TYPE_LABELS[resource.type] || resource.type) + ' – ' +
        (RESOURCE_STATUS_LABELS[resource.status] || resource.status),
      'reservation-etat'
    ));
    if (resource.description) {
      item.appendChild(A.createElement('p', resource.description, 'reservation-note'));
    }
    if (resource.capacity !== null && resource.capacity !== undefined) {
      item.appendChild(A.createElement('p', 'Capacité indicative : ' + resource.capacity, 'reservation-note'));
    }
    if (resource.usage_info) {
      item.appendChild(A.createElement('p', 'Usage : ' + resource.usage_info, 'reservation-note'));
    }
    var actions = A.createElement('div', null, 'actions');
    var historyButton = A.createElement('button', TEXTS.historyButton, 'bouton');
    historyButton.type = 'button';
    historyButton.addEventListener('click', function () {
      showResourceHistory(resource);
    });
    actions.appendChild(historyButton);
    if (resource.status === 'active') {
      var archiveButton = A.createElement('button', TEXTS.archiveButton, 'bouton');
      archiveButton.type = 'button';
      archiveButton.addEventListener('click', function () {
        askArchive(resource, archiveButton);
      });
      actions.appendChild(archiveButton);
    }
    item.appendChild(actions);
    return item;
  }

  function renderResources() {
    A.clearElement(resourceList);
    resources.forEach(function (resource) {
      resourceList.appendChild(renderResource(resource));
    });
    if (resources.length === 0) {
      A.setText(resourcesStatus, TEXTS.emptyResources);
    } else {
      var archived = resources.filter(function (r) { return r.status === 'archivee'; }).length;
      A.setText(
        resourcesStatus,
        resources.length + (resources.length > 1 ? ' ressources, dont ' : ' ressource, dont ') +
          archived + (archived > 1 ? ' archivées.' : ' archivée.')
      );
    }
  }

  function loadResources() {
    resourcesRequest += 1;
    var current = resourcesRequest;
    A.setText(resourcesStatus, TEXTS.loadingResources);
    return A.api('/resources?include_archived=true').then(
      function (body) {
        if (current !== resourcesRequest) {
          return;
        }
        resources = body && Array.isArray(body.resources) ? body.resources : [];
        resourcesById = {};
        resources.forEach(function (resource) {
          resourcesById[resource.id] = resource;
        });
        resetResourceFilter(resources);
        renderResources();
      },
      function (error) {
        if (current !== resourcesRequest) {
          return;
        }
        if (isForbidden(error)) {
          showForbidden();
          return;
        }
        A.clearElement(resourceList);
        A.setText(resourcesStatus, errorText(error));
      }
    );
  }

  function showResourceHistory(resource) {
    resourceFilter.value = String(resource.id);
    startInput.value = '';
    endInput.value = '';
    stateFilter.value = '';
    applyFilters();
    bookingsTitle.focus();
  }

  /* --- Archivage ---------------------------------------------------------- */

  function askArchive(resource, opener) {
    pendingResource = resource;
    A.setText(archiveDialogTitle, TEXTS.archiveTitlePrefix + resource.name + TEXTS.archiveTitleSuffix);
    A.setText(archiveDialogText, TEXTS.archiveQuestionPrefix + resource.name + TEXTS.archiveQuestionSuffix);
    confirmArchiveButton.disabled = false;
    openDialog(archiveDialog, abortArchiveButton, opener);
  }

  function abortArchive() {
    if (!pendingResource) {
      return;
    }
    pendingResource = null;
    closeDialog(archiveDialog);
    A.setText(resourcesMessage, TEXTS.archiveAborted);
  }

  /* Seul ce gestionnaire, branché sur « Confirmer l'archivage », archive. */
  function confirmArchive() {
    var resource = pendingResource;
    if (!resource) {
      return;
    }
    pendingResource = null;
    confirmArchiveButton.disabled = true;
    closeDialog(archiveDialog);
    A.setText(resourcesMessage, TEXTS.archiving);
    A.api('/resources/' + encodeURIComponent(resource.id) + '/archive', { method: 'POST' }).then(
      function (updated) {
        if (!updated || updated.status !== 'archivee') {
          A.setText(resourcesMessage, TEXTS.archiveFailedPrefix + A.MESSAGES.unexpected);
        } else {
          A.setText(resourcesMessage, TEXTS.archivedPrefix + updated.name + '.');
        }
        loadResources();
      },
      function (error) {
        if (isForbidden(error)) {
          showForbidden();
          return;
        }
        A.setText(resourcesMessage, TEXTS.archiveFailedPrefix + errorText(error));
        if (error && error.kind === 'api') {
          loadResources();
        }
      }
    );
  }

  /* --- Création de ressource ----------------------------------------------- */

  function updateUsageField() {
    var isRoom = typeInput.value === 'salle';
    usageField.hidden = !isRoom;
    usageInput.disabled = !isRoom;
  }

  /* Corps de POST /api/v1/resources, ou message d'erreur (chaîne). */
  function buildResourceBody() {
    var name = nameInput.value.trim();
    if (!name) {
      return TEXTS.nameRequired;
    }
    var capacity = null;
    var capacityText = capacityInput.value.trim();
    if ((capacityInput.validity && capacityInput.validity.badInput) ||
        (capacityText && !/^[0-9]+$/.test(capacityText))) {
      return TEXTS.capacityInvalid;
    }
    if (capacityText) {
      capacity = Number(capacityText);
      if (!Number.isSafeInteger(capacity) || capacity < 1) {
        return TEXTS.capacityInvalid;
      }
    }
    var body = {
      type: typeInput.value,
      name: name,
      description: descriptionInput.value,
      capacity: capacity
    };
    if (body.type === 'salle') {
      body.usage_info = usageInput.value.trim() ? usageInput.value : null;
    }
    return body;
  }

  function fieldsText(error) {
    if (!error || !Array.isArray(error.details)) {
      return '';
    }
    var labels = [];
    error.details.forEach(function (detail) {
      var label = detail && FIELD_LABELS[detail.location];
      if (label && labels.indexOf(label) === -1) {
        labels.push(label);
      }
    });
    return labels.length ? TEXTS.fieldsPrefix + labels.join(', ') + '.' : '';
  }

  function createResource() {
    var body = buildResourceBody();
    if (typeof body === 'string') {
      A.setText(createMessage, body);
      createMessage.className = 'message message-erreur';
      return;
    }
    createButton.disabled = true;
    createMessage.className = 'message';
    A.setText(createMessage, TEXTS.creating);
    A.api('/resources', { method: 'POST', body: body }).then(
      function (created) {
        createButton.disabled = false;
        if (!created || typeof created.id !== 'number') {
          createMessage.className = 'message message-erreur';
          A.setText(createMessage, TEXTS.createFailedPrefix + A.MESSAGES.unexpected);
          return;
        }
        resourceForm.reset();
        updateUsageField();
        createMessage.className = 'message message-succes';
        A.setText(createMessage, TEXTS.createdPrefix + created.name + '.');
        loadResources();
      },
      function (error) {
        createButton.disabled = false;
        if (isForbidden(error)) {
          showForbidden();
          return;
        }
        // 400 : message de l'API à côté du formulaire, avec les champs visés.
        createMessage.className = 'message message-erreur';
        A.setText(createMessage, TEXTS.createFailedPrefix + errorText(error) + fieldsText(error));
      }
    );
  }

  /* --- Réservations ----------------------------------------------------------- */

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

  /* Contrôle de la période ; renvoie un message d'erreur ou null. */
  function checkPeriod(startValue, endValue) {
    if (!startValue && !endValue) {
      return null;
    }
    if (!startValue || !endValue) {
      return TEXTS.missingDate;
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

  /* Paramètres de GET /api/v1/bookings pour les filtres appliqués. */
  function bookingsQuery(filters, page) {
    var params = new URLSearchParams();
    if (filters.resourceId) {
      params.set('resource_id', filters.resourceId);
    }
    if (filters.start && filters.end) {
      // Heures de Paris : de l'ouverture du premier jour à la fermeture du dernier.
      params.set('start', filters.start + 'T' + OPENING_HOUR);
      params.set('end', filters.end + 'T' + CLOSING_HOUR);
    }
    if (filters.status) {
      params.set('status', filters.status);
    }
    params.set('page', String(page));
    return '/bookings?' + params.toString();
  }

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

  /* L'administrateur peut annuler toute réservation confirmée. */
  function canCancel(booking) {
    return booking.status === 'confirmee';
  }

  /* « lundi 3 juin 2030 de 10 h 00 à 10 h 30 » */
  function slotText(booking) {
    return A.formatDate(booking.start) + ' de ' + A.formatTime(booking.start) + ' à ' + A.formatTime(booking.end);
  }

  function authorName(booking) {
    return booking.user && booking.user.display_name ? booking.user.display_name : 'auteur inconnu';
  }

  function renderBooking(booking, now) {
    var state = stateOf(booking, now);
    var item = A.createElement('li', null, 'reservation reservation-' + state);
    item.appendChild(A.createElement('h3', A.formatDate(booking.start), 'reservation-date'));
    item.appendChild(A.createElement(
      'p',
      A.formatTime(booking.start) + ' – ' + A.formatTime(booking.end) + ' (heure de Paris)',
      'reservation-heures'
    ));
    item.appendChild(A.createElement('p', 'Réservée par : ' + authorName(booking), 'reservation-auteur'));
    var stateLine = A.createElement('p', 'État : ', 'reservation-etat');
    stateLine.appendChild(A.createElement('strong', STATE_LABELS[state], 'etat etat-' + state));
    item.appendChild(stateLine);

    var list = A.createElement('ul', null, 'reservation-ressources');
    (booking.resources || []).forEach(function (resource) {
      var known = resourcesById[resource.id];
      list.appendChild(A.createElement('li', resourceLabel({
        name: resource.name,
        type: resource.type,
        status: known ? known.status : 'active'
      })));
    });
    item.appendChild(list);

    if (booking.note) {
      item.appendChild(A.createElement('p', 'Note : ' + booking.note, 'reservation-note'));
    }
    if (state === 'cancelled' && booking.cancelled_at) {
      var cancelledText = 'Annulée le ' + A.formatDateTime(booking.cancelled_at);
      if (booking.cancelled_by && booking.cancelled_by.display_name) {
        cancelledText += ' par ' + booking.cancelled_by.display_name;
      }
      item.appendChild(A.createElement('p', cancelledText + '.', 'aide'));
    }
    if (canCancel(booking)) {
      var button = A.createElement('button', TEXTS.cancelButton, 'bouton');
      button.type = 'button';
      button.addEventListener('click', function () {
        askCancel(booking, button);
      });
      item.appendChild(button);
    }
    return item;
  }

  function updatePagination(total) {
    var pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    previousButton.disabled = currentPage <= 1;
    nextButton.disabled = currentPage >= pages;
    A.setText(
      paginationInfo,
      total > 0 ? 'Page ' + currentPage + ' sur ' + pages : ''
    );
  }

  function clearBookings() {
    A.clearElement(bookingList);
    previousButton.disabled = true;
    nextButton.disabled = true;
    A.setText(paginationInfo, '');
  }

  function loadBookings() {
    bookingsRequest += 1;
    var current = bookingsRequest;
    clearBookings();
    A.setText(bookingsStatus, TEXTS.loadingBookings);
    return A.api(bookingsQuery(appliedFilters, currentPage)).then(
      function (body) {
        if (current !== bookingsRequest) {
          return;
        }
        var items = body && Array.isArray(body.items) ? body.items : [];
        var total = body && typeof body.total === 'number' ? body.total : items.length;
        if (items.length === 0 && currentPage > 1 && total > 0) {
          // Page devenue vide (annulations, filtres) : retour à la dernière page.
          currentPage = Math.max(1, Math.ceil(total / PAGE_SIZE));
          loadBookings();
          return;
        }
        var now = Date.now();
        items.forEach(function (booking) {
          bookingList.appendChild(renderBooking(booking, now));
        });
        updatePagination(total);
        if (total === 0) {
          A.setText(bookingsStatus, TEXTS.emptyBookings);
        } else {
          var first = (currentPage - 1) * PAGE_SIZE + 1;
          A.setText(
            bookingsStatus,
            total + (total > 1 ? ' réservations' : ' réservation') +
              ' ; affichage de ' + first + ' à ' + (first + items.length - 1) + '.'
          );
        }
      },
      function (error) {
        if (current !== bookingsRequest) {
          return;
        }
        if (isForbidden(error)) {
          showForbidden();
          return;
        }
        clearBookings();
        A.setText(bookingsStatus, errorText(error));
      }
    );
  }

  function applyFilters() {
    var problem = checkPeriod(startInput.value, endInput.value);
    if (problem) {
      bookingsRequest += 1;
      clearBookings();
      A.setText(bookingsStatus, problem);
      return;
    }
    appliedFilters = {
      resourceId: resourceFilter.value,
      start: startInput.value,
      end: endInput.value,
      status: stateFilter.value
    };
    currentPage = 1;
    A.setText(bookingsMessage, '');
    loadBookings();
  }

  /* --- Annulation ----------------------------------------------------------------- */

  function askCancel(booking, opener) {
    pendingBooking = booking;
    A.setText(
      cancelDialogText,
      TEXTS.cancelQuestionPrefix + authorName(booking) + ', ' + slotText(booking) + TEXTS.cancelQuestionSuffix
    );
    confirmCancelButton.disabled = false;
    openDialog(cancelDialog, abortCancelButton, opener);
  }

  function abortCancel() {
    if (!pendingBooking) {
      return;
    }
    pendingBooking = null;
    closeDialog(cancelDialog);
    A.setText(bookingsMessage, TEXTS.cancelAborted);
  }

  function confirmCancel() {
    var booking = pendingBooking;
    if (!booking) {
      return;
    }
    pendingBooking = null;
    confirmCancelButton.disabled = true;
    closeDialog(cancelDialog);
    var slot = slotText(booking);
    A.setText(bookingsMessage, TEXTS.cancelling);
    A.api('/bookings/' + encodeURIComponent(booking.id) + '/cancel', { method: 'POST' }).then(
      function (updated) {
        if (!updated || updated.status !== 'annulee') {
          // Réponse inattendue : rien n'est présenté comme un succès.
          A.setText(bookingsMessage, TEXTS.cancelFailedPrefix + A.MESSAGES.unexpected);
        } else {
          A.setText(bookingsMessage, TEXTS.cancelledPrefix + authorName(booking) + ', ' + slot + '.');
        }
        loadBookings();
      },
      function (error) {
        if (isForbidden(error)) {
          showForbidden();
          return;
        }
        // 404 ou 409 : message de l'API tel quel, puis liste rechargée.
        A.setText(bookingsMessage, TEXTS.cancelFailedPrefix + errorText(error));
        if (error && error.kind === 'api') {
          loadBookings();
        }
      }
    );
  }

  /* --- Démarrage ---------------------------------------------------------------- */

  function bindEvents() {
    filterForm.addEventListener('submit', function (event) {
      event.preventDefault();
      applyFilters();
    });
    previousButton.addEventListener('click', function () {
      if (currentPage > 1) {
        currentPage -= 1;
        loadBookings();
      }
    });
    nextButton.addEventListener('click', function () {
      currentPage += 1;
      loadBookings();
    });
    typeInput.addEventListener('change', updateUsageField);
    resourceForm.addEventListener('submit', function (event) {
      event.preventDefault();
      createResource();
    });
    confirmCancelButton.addEventListener('click', confirmCancel);
    abortCancelButton.addEventListener('click', abortCancel);
    watchDialog(cancelDialog, abortCancel);
    confirmArchiveButton.addEventListener('click', confirmArchive);
    abortArchiveButton.addEventListener('click', abortArchive);
    watchDialog(archiveDialog, abortArchive);
  }

  function start() {
    A.setText(status, TEXTS.checking);
    A.fetchCurrentUser({ expiredOn401: false }).then(
      function (user) {
        A.initNavigation(user, status);
        if (!A.isAdmin(user)) {
          showForbidden();
          return;
        }
        forbiddenNotice.hidden = true;
        adminZone.hidden = false;
        if (adminLink) {
          adminLink.hidden = false;
        }
        A.setText(status, TEXTS.ready);
        bindEvents();
        updateUsageField();
        loadResources().then(function () {
          if (!adminZone.hidden) {
            applyFilters();
          }
        });
      },
      function (error) {
        A.setText(status, errorText(error));
      }
    );
  }

  start();
})();
