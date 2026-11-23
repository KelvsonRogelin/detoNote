import 'package:flutter/foundation.dart';

import '../../../core/models/catalog.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_exception.dart';
import '../data/library_repository.dart';

enum LibraryStatus { loading, loaded, error }

/// Estado da aba "Minha Biblioteca" e das acoes de adicionar/editar jogos.
///
/// O controller carrega a biblioteca completa (sem filtro no servidor) e aplica
/// o filtro de status localmente, para que [containsGame] responda rapidamente
/// na aba "Catálogo".
class LibraryController extends ChangeNotifier {
  LibraryController(this._repository);

  final LibraryRepository _repository;

  LibraryStatus _status = LibraryStatus.loading;
  List<LibraryEntry> _entries = const <LibraryEntry>[];
  LibraryFilter _filter = LibraryFilter.none;
  String? _errorMessage;

  LibraryStatus get status => _status;
  List<LibraryEntry> get entries => _entries;
  LibraryFilter get filter => _filter;
  GameStatus? get statusFilter => _filter.status;
  String? get errorMessage => _errorMessage;
  bool get hasFilter => _filter.isNotEmpty;

  /// Gêneros presentes na biblioteca, para o builder personalizado.
  List<String> get availableGenres {
    final Set<String> genres = <String>{};
    for (final LibraryEntry entry in _entries) {
      final String? genre = entry.game.genre;
      if (genre != null && genre.isNotEmpty) genres.add(genre);
    }
    final List<String> sorted = genres.toList()..sort();
    return sorted;
  }

  /// Plataformas presentes na biblioteca, para o builder personalizado.
  List<Platform> get availablePlatforms {
    final Map<int, Platform> byId = <int, Platform>{};
    for (final LibraryEntry entry in _entries) {
      final Platform? platform = entry.platform;
      if (platform != null) byId[platform.id] = platform;
    }
    final List<Platform> sorted = byId.values.toList()
      ..sort((Platform a, Platform b) => a.name.compareTo(b.name));
    return sorted;
  }

  /// Entradas visiveis conforme o filtro selecionado.
  List<LibraryEntry> get visibleEntries =>
      _entries.where(_filter.matches).toList(growable: false);

  bool containsGame(int gameId) => entryFor(gameId) != null;

  LibraryEntry? entryFor(int gameId) {
    for (final LibraryEntry entry in _entries) {
      if (entry.game.id == gameId) return entry;
    }
    return null;
  }

  Future<void> load() async {
    _status = LibraryStatus.loading;
    _errorMessage = null;
    notifyListeners();
    await _reload();
  }

  Future<void> refresh() => load();

  /// Define o filtro completo (usado pelo builder personalizado).
  void setFilter(LibraryFilter filter) {
    _filter = filter;
    notifyListeners();
  }

  /// Atalho dos chips de status: mantém os demais critérios do builder.
  void setStatusFilter(GameStatus? status) {
    setFilter(_filter.copyWith(status: status, clearStatus: status == null));
  }

  void clearFilter() => setFilter(LibraryFilter.none);

  /// Adiciona um jogo a biblioteca. Lanca [ApiException] em caso de erro.
  /// `purchased` ja entra marcado (usado pelo check "Comprado" do catalogo).
  Future<LibraryEntry> add(
    int gameId, {
    GameStatus status = GameStatus.wantToPlay,
    bool purchased = false,
  }) async {
    final LibraryEntry entry = await _repository.addEntry(
      gameId: gameId,
      status: status,
      purchased: purchased,
    );
    _entries = <LibraryEntry>[entry, ..._entries];
    _sortEntries();
    _status = LibraryStatus.loaded;
    notifyListeners();
    return entry;
  }

  /// Atualiza um item existente. `changes` traz apenas os campos editados.
  /// Lanca [ApiException] em caso de erro.
  Future<LibraryEntry> update(int gameId, Map<String, dynamic> changes) async {
    final LibraryEntry updated = await _repository.updateEntry(gameId, changes);
    _entries = _entries
        .map((LibraryEntry entry) => entry.game.id == gameId ? updated : entry)
        .toList(growable: false);
    _sortEntries();
    notifyListeners();
    return updated;
  }

  /// Remove um jogo da biblioteca. Lanca [ApiException] em caso de erro.
  Future<void> remove(int gameId) async {
    await _repository.removeEntry(gameId);
    _entries = _entries
        .where((LibraryEntry entry) => entry.game.id != gameId)
        .toList(growable: false);
    notifyListeners();
  }

  /// Ordena por prioridade (Alta -> Baixa; sem prioridade por ultimo) e, em
  /// empate, pelo mais recentemente atualizado — igual à ordenação da API.
  void _sortEntries() {
    _entries = _entries.toList()
      ..sort((LibraryEntry a, LibraryEntry b) {
        final int byPriority = _priorityRank(
          a.priority,
        ).compareTo(_priorityRank(b.priority));
        if (byPriority != 0) return byPriority;
        return b.updatedAt.compareTo(a.updatedAt);
      });
  }

  int _priorityRank(Priority? priority) {
    switch (priority) {
      case Priority.high:
        return 0;
      case Priority.medium:
        return 1;
      case Priority.low:
        return 2;
      case null:
        return 3;
    }
  }

  Future<void> _reload() async {
    try {
      _entries = await _repository.listEntries();
      _sortEntries();
      _status = LibraryStatus.loaded;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      _status = LibraryStatus.error;
    }
    notifyListeners();
  }
}
