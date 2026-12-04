import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../../core/models/catalog.dart';
import '../../../core/network/api_exception.dart';
import '../data/catalog_repository.dart';

enum CatalogStatus { loading, loaded, error }

/// Estado da aba "Catálogo": busca e filtros combinaveis.
class CatalogController extends ChangeNotifier {
  CatalogController(this._repository);

  final CatalogRepository _repository;

  /// Aguarda o usuario parar de digitar antes de consultar a API.
  static const Duration _searchDebounce = Duration(milliseconds: 350);

  CatalogStatus _status = CatalogStatus.loading;
  List<Game> _games = const <Game>[];
  List<Platform> _platforms = const <Platform>[];
  List<String> _genres = const <String>[];
  int _total = 0;
  String _query = '';
  int? _platformId;
  String? _genre;
  bool _newReleasesOnly = false;
  String? _errorMessage;
  Timer? _debounceTimer;
  int _page = 1;
  bool _hasMore = false;
  bool _loadingMore = false;

  CatalogStatus get status => _status;
  List<Game> get games => _games;
  List<Platform> get platforms => _platforms;
  List<String> get genres => _genres;
  int get total => _total;
  String get query => _query;
  int? get platformId => _platformId;
  String? get genre => _genre;
  bool get newReleasesOnly => _newReleasesOnly;
  String? get errorMessage => _errorMessage;

  /// Ha uma proxima pagina a carregar (scroll infinito).
  bool get hasMore => _hasMore;

  /// Uma pagina adicional esta sendo carregada no momento.
  bool get loadingMore => _loadingMore;

  /// Ha algum filtro ativo (usado para diferenciar "catalogo vazio" de
  /// "nada encontrado").
  bool get hasFilter =>
      _query.trim().isNotEmpty || _platformId != null || _genre != null || _newReleasesOnly;

  /// Carrega opcoes de filtro e a primeira pagina de jogos.
  Future<void> load() async {
    await Future.wait(<Future<void>>[_fetchPlatforms(), _fetchGenres()]);
    await _fetchGames();
  }

  void onQueryChanged(String value) {
    _query = value;
    _debounceTimer?.cancel();
    _debounceTimer = Timer(_searchDebounce, _fetchGames);
  }

  void selectPlatform(int? platformId) {
    if (_platformId == platformId) return;
    _platformId = platformId;
    _fetchGames();
  }

  void selectGenre(String? genre) {
    if (_genre == genre) return;
    _genre = genre;
    _fetchGames();
  }

  void setNewReleasesOnly(bool value) {
    if (_newReleasesOnly == value) return;
    _newReleasesOnly = value;
    _fetchGames();
  }

  /// Limpa plataforma, genero e lancamentos (a busca por texto e mantida).
  void clearFilters() {
    if (_platformId == null && _genre == null && !_newReleasesOnly) return;
    _platformId = null;
    _genre = null;
    _newReleasesOnly = false;
    _fetchGames();
  }

  Future<void> retry() => _fetchGames();

  Future<void> _fetchPlatforms() async {
    try {
      _platforms = await _repository.listPlatforms();
    } on ApiException {
      // Sem plataformas o filtro fica indisponivel, mas a busca continua.
    }
  }

  Future<void> _fetchGenres() async {
    try {
      _genres = await _repository.listGenres();
    } on ApiException {
      // Sem generos, os demais filtros continuam disponiveis.
    }
  }

  Future<void> _fetchGames() async {
    _status = CatalogStatus.loading;
    _errorMessage = null;
    notifyListeners();

    try {
      final GamePage page = await _repository.searchGames(
        query: _query,
        platformId: _platformId,
        genre: _genre,
        newReleases: _newReleasesOnly,
      );
      _games = page.items;
      _total = page.total;
      _page = page.page;
      _hasMore = _games.length < _total;
      _status = CatalogStatus.loaded;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      _status = CatalogStatus.error;
    }
    notifyListeners();
  }

  /// Carrega a proxima pagina e acrescenta os itens a lista (scroll infinito).
  Future<void> loadMore() async {
    if (_loadingMore || !_hasMore || _status != CatalogStatus.loaded) return;
    _loadingMore = true;
    notifyListeners();

    try {
      final GamePage page = await _repository.searchGames(
        query: _query,
        platformId: _platformId,
        genre: _genre,
        newReleases: _newReleasesOnly,
        page: _page + 1,
      );
      _page = page.page;
      _total = page.total;
      _games = <Game>[..._games, ...page.items];
      _hasMore = _games.length < _total;
    } on ApiException {
      // Falha pontual: mantem a lista atual e permite tentar rolar de novo.
    } finally {
      _loadingMore = false;
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _debounceTimer?.cancel();
    super.dispose();
  }
}
