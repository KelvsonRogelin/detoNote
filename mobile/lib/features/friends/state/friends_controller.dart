import 'package:flutter/foundation.dart';

import '../../../core/models/friend.dart';
import '../../../core/network/api_exception.dart';
import '../data/friends_repository.dart';

enum FriendsStatus { loading, loaded, error }

/// Estado da tela de Amigos: lista de amigos e pedidos pendentes.
class FriendsController extends ChangeNotifier {
  FriendsController(this._repository);

  final FriendsRepository _repository;

  FriendsStatus _status = FriendsStatus.loading;
  List<Friend> _friends = const <Friend>[];
  List<FriendRequest> _requests = const <FriendRequest>[];
  String? _errorMessage;
  bool _busy = false;

  FriendsStatus get status => _status;
  List<Friend> get friends => _friends;
  String? get errorMessage => _errorMessage;

  /// `true` enquanto uma acao (enviar/aceitar/recusar/remover) esta em curso.
  bool get busy => _busy;

  /// Pedidos recebidos e ainda sem resposta.
  List<FriendRequest> get incoming => _requests
      .where(
        (FriendRequest request) =>
            request.isIncoming && request.status == FriendshipStatus.pending,
      )
      .toList(growable: false);

  /// Pedidos enviados aguardando resposta.
  List<FriendRequest> get outgoing => _requests
      .where(
        (FriendRequest request) =>
            !request.isIncoming && request.status == FriendshipStatus.pending,
      )
      .toList(growable: false);

  Future<void> load() async {
    _status = FriendsStatus.loading;
    _errorMessage = null;
    notifyListeners();
    await _reload();
  }

  Future<void> refresh() => load();

  Future<void> _reload() async {
    try {
      final List<Object> results = await Future.wait(<Future<Object>>[
        _repository.listFriends(),
        _repository.listRequests(),
      ]);
      _friends = results[0] as List<Friend>;
      _requests = results[1] as List<FriendRequest>;
      _status = FriendsStatus.loaded;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      _status = FriendsStatus.error;
    }
    notifyListeners();
  }

  /// Envia um pedido de amizade pelo username. Lanca [ApiException] em erro.
  Future<void> sendRequest(String username) async {
    _busy = true;
    notifyListeners();
    try {
      await _repository.sendRequest(username);
      _requests = await _repository.listRequests();
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  /// Aceita um pedido recebido: o outro jogador vira amigo. Lanca em erro.
  Future<void> accept(FriendRequest request) async {
    _busy = true;
    notifyListeners();
    try {
      await _repository.accept(request.id);
      await _reload();
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  /// Recusa um pedido recebido. Lanca [ApiException] em erro.
  Future<void> reject(FriendRequest request) async {
    _busy = true;
    notifyListeners();
    try {
      await _repository.reject(request.id);
      _requests = _requests
          .where((FriendRequest item) => item.id != request.id)
          .toList(growable: false);
    } finally {
      _busy = false;
      notifyListeners();
    }
  }

  /// Desfaz a amizade com [friend]. Lanca [ApiException] em erro.
  Future<void> remove(Friend friend) async {
    _busy = true;
    notifyListeners();
    try {
      await _repository.remove(friend.id);
      _friends = _friends
          .where((Friend item) => item.id != friend.id)
          .toList(growable: false);
    } finally {
      _busy = false;
      notifyListeners();
    }
  }
}
