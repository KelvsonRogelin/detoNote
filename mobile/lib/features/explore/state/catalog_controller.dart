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
  final Set<int> _platformIds = <int>{};
  final Set<String> _selectedGenres = <String>{};
  bool _newReleasesOnly = false;
  String _sort = 'asc';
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

  /// Plataformas selecionadas (filtro combina varias com OU logico).
  Set<int> get platformIds => Set<int>.unmodifiable(_platformIds);

  /// Generos selecionados (filtro combina varios com OU logico).
  Set<String> get selectedGenres => Set<String>.unmodifiable(_selectedGenres);

  bool get newReleasesOnly => _newReleasesOnly;

  /// Ordenacao alfabetica do catalogo: `asc` (padrao) ou `desc`.
  String get sort => _sort;
  String? get errorMessage => _errorMessage;

  /// Ha uma proxima pagina a carregar (scroll infinito).
  bool get hasMore => _hasMore;

  /// Uma pagina adicional esta sendo carregada no momento.
  bool get loadingMore => _loadingMore;

  /// Ha algum filtro ativo (usado para diferenciar "catalogo vazio" de
  /// "nada encontrado").
  bool get hasFilter =>
      _query.trim().isNotEmpty ||
      _platformIds.isNotEmpty ||
      _selectedGenres.isNotEmpty ||
      _newReleasesOnly;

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

  /// Adiciona/remove uma plataforma do filtro (selecao multipla).
  void togglePlatform(int platformId) {
    if (!_platformIds.remove(platformId)) {
      _platformIds.add(platformId);
    }
    _fetchGames();
  }

  /// Remove todas as plataformas do filtro.
  void clearPlatforms() {
    if (_platformIds.isEmpty) return;
    _platformIds.clear();
    _fetchGames();
  }

  /// Adiciona/remove um genero do filtro (selecao multipla).
  void toggleGenre(String genre) {
    if (!_selectedGenres.remove(genre)) {
      _selectedGenres.add(genre);
    }
    _fetchGames();
  }

  /// Remove todos os generos do filtro.
  void clearGenres() {
    if (_selectedGenres.isEmpty) return;
    _selectedGenres.clear();
    _fetchGames();
  }

  void setNewReleasesOnly(bool value) {
    if (_newReleasesOnly == value) return;
    _newReleasesOnly = value;
    _fetchGames();
  }

  /// Define a ordenacao alfabetica (`asc` ou `desc`).
  void selectSort(String sort) {
    final String normalized = sort == 'desc' ? 'desc' : 'asc';
    if (_sort == normalized) return;
    _sort = normalized;
    _fetchGames();
  }

  /// Limpa plataformas, generos e lancamentos (a busca por texto e mantida).
  void clearFilters() {
    if (_platformIds.isEmpty && _selectedGenres.isEmpty && !_newReleasesOnly) return;
    _platformIds.clear();
    _selectedGenres.clear();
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
        platformIds: _platformIds.toList(growable: false),
        genres: _selectedGenres.toList(growable: false),
        newReleases: _newReleasesOnly,
        sort: _sort,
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
        platformIds: _platformIds.toList(growable: false),
        genres: _selectedGenres.toList(growable: false),
        newReleases: _newReleasesOnly,
        sort: _sort,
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
