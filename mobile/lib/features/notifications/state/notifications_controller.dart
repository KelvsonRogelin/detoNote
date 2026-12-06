import 'package:flutter/foundation.dart';

import '../../../core/models/app_notification.dart';
import '../../../core/network/api_exception.dart';
import '../data/notifications_repository.dart';

/// Estado do sino de notificacoes (badge e lista).
///
/// O feed e recarregado ao abrir cada aba relevante; a API faz a "checagem ao
/// abrir" dos lancamentos da lista de desejo na mesma chamada.
class NotificationsController extends ChangeNotifier {
  NotificationsController(this._repository);

  final NotificationsRepository _repository;

  NotificationFeed _feed = NotificationFeed.empty;
  bool _loading = false;
  String? _errorMessage;

  NotificationFeed get feed => _feed;
  List<AppNotification> get items => _feed.items;
  int get unread => _feed.unread;
  bool get loading => _loading;
  String? get errorMessage => _errorMessage;

  Future<void> load() async {
    _loading = true;
    _errorMessage = null;
    notifyListeners();
    await _reload();
  }

  Future<void> refresh() => load();

  Future<void> _reload() async {
    try {
      _feed = await _repository.feed();
      _errorMessage = null;
    } on ApiException catch (error) {
      _errorMessage = error.message;
    }
    _loading = false;
    notifyListeners();
  }

  /// Marca uma notificacao como lida e atualiza o badge.
  Future<void> markRead(AppNotification item) async {
    if (item.read) return;
    try {
      await _repository.markRead(item.id);
      _feed = await _repository.feed();
      notifyListeners();
    } on ApiException {
      // Falha silenciosa: o sino continua com o estado anterior.
    }
  }

  Future<void> markAllRead() async {
    if (_feed.unread == 0) return;
    try {
      await _repository.markAllRead();
      _feed = await _repository.feed();
      notifyListeners();
    } on ApiException {
      // Falha silenciosa: o sino continua com o estado anterior.
    }
  }
}
