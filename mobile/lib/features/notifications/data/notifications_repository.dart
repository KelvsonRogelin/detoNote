import '../../../core/models/app_notification.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints autenticados do sino (`/notifications`).
class NotificationsRepository {
  NotificationsRepository(this._api);

  final ApiClient _api;

  /// Feed do sino. A propria API sincroniza os lancamentos da lista de desejo
  /// ("checagem ao abrir") antes de responder.
  Future<NotificationFeed> feed() async {
    return NotificationFeed.fromJson(await _api.get('/notifications'));
  }

  Future<void> markRead(int notificationId) async {
    await _api.post('/notifications/$notificationId/read');
  }

  Future<void> markAllRead() async {
    await _api.post('/notifications/read-all');
  }
}
