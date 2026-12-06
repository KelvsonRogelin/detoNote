import '../../../core/models/friend.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints autenticados de amigos (`/friends`).
class FriendsRepository {
  FriendsRepository(this._api);

  final ApiClient _api;

  /// Amigos confirmados do jogador.
  Future<List<Friend>> listFriends() async {
    final Map<String, dynamic> json = await _api.get('/friends');
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map((dynamic item) => Friend.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  /// Pedidos pendentes recebidos e enviados.
  Future<List<FriendRequest>> listRequests() async {
    final Map<String, dynamic> json = await _api.get('/friends/requests');
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map(
          (dynamic item) => FriendRequest.fromJson(item as Map<String, dynamic>),
        )
        .toList(growable: false);
  }

  /// Envia um pedido de amizade informando o username do outro jogador.
  Future<FriendRequest> sendRequest(String username) async {
    return FriendRequest.fromJson(
      await _api.post(
        '/friends/requests',
        body: <String, dynamic>{'username': username.trim()},
      ),
    );
  }

  Future<FriendRequest> accept(int requestId) async {
    return FriendRequest.fromJson(
      await _api.post('/friends/requests/$requestId/accept'),
    );
  }

  Future<FriendRequest> reject(int requestId) async {
    return FriendRequest.fromJson(
      await _api.post('/friends/requests/$requestId/reject'),
    );
  }

  /// Desfaz a amizade com [friendId].
  Future<void> remove(int friendId) async {
    await _api.delete('/friends/$friendId');
  }

  /// Biblioteca de um amigo: status e progresso, sem a nota privada.
  Future<List<LibraryEntry>> friendLibrary(int friendId) async {
    final Map<String, dynamic> json = await _api.get('/friends/$friendId/library');
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map((dynamic item) => LibraryEntry.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }
}
