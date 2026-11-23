import '../../../core/models/library.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints autenticados da biblioteca (`/library`).
class LibraryRepository {
  LibraryRepository(this._api);

  final ApiClient _api;

  /// Lista a biblioteca do usuario. `status` e opcional (filtro no servidor).
  Future<List<LibraryEntry>> listEntries({GameStatus? status}) async {
    final Map<String, String>? query = status == null
        ? null
        : <String, String>{'status': status.value};
    final Map<String, dynamic> json = await _api.get('/library', query: query);
    final List<dynamic> raw =
        json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map(
          (dynamic item) => LibraryEntry.fromJson(item as Map<String, dynamic>),
        )
        .toList(growable: false);
  }

  /// Adiciona um jogo a biblioteca.
  Future<LibraryEntry> addEntry({
    required int gameId,
    GameStatus status = GameStatus.wantToPlay,
    int? platformId,
    Priority? priority,
    int progress = 0,
    bool purchased = false,
    String? privateNote,
  }) async {
    final Map<String, dynamic> body = <String, dynamic>{
      'game_id': gameId,
      'status': status.value,
      'progress': progress,
      'purchased': purchased,
      'platform_id': ?platformId,
      if (priority != null) 'priority': priority.value,
      if (privateNote != null && privateNote.isNotEmpty)
        'private_note': privateNote,
    };
    return LibraryEntry.fromJson(await _api.post('/library', body: body));
  }

  /// Atualiza um item da biblioteca. `changes` traz apenas os campos editados
  /// (enviar `null` limpa o campo, ex.: remover a prioridade).
  Future<LibraryEntry> updateEntry(
    int gameId,
    Map<String, dynamic> changes,
  ) async {
    return LibraryEntry.fromJson(
      await _api.patch('/library/$gameId', body: changes),
    );
  }

  Future<void> removeEntry(int gameId) async {
    await _api.delete('/library/$gameId');
  }
}
