import '../../../core/models/catalog.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints publicos do catalogo (`/games`, `/platforms`, `/genres`).
class CatalogRepository {
  CatalogRepository(this._api);

  final ApiClient _api;

  /// Lista/busca jogos. Todos os filtros sao opcionais.
  ///
  /// [platformIds] e [genres] aceitam multiplas selecoes (enviadas como
  /// parametros repetidos) e [sort] define a ordenacao alfabetica (`asc` ou `desc`).
  Future<GamePage> searchGames({
    String? query,
    List<int> platformIds = const <int>[],
    List<String> genres = const <String>[],
    bool newReleases = false,
    String sort = 'asc',
    int page = 1,
    int pageSize = 20,
  }) async {
    final Map<String, dynamic> params = <String, dynamic>{
      'page': '$page',
      'page_size': '$pageSize',
      'sort': sort,
    };
    final String trimmedQuery = query?.trim() ?? '';
    if (trimmedQuery.isNotEmpty) params['q'] = trimmedQuery;
    if (platformIds.isNotEmpty) {
      params['platform_id'] = platformIds.map((int id) => '$id').toList(growable: false);
    }
    final List<String> selectedGenres =
        genres.where((String genre) => genre.trim().isNotEmpty).toList(growable: false);
    if (selectedGenres.isNotEmpty) params['genre'] = selectedGenres;
    if (newReleases) params['new_releases'] = 'true';

    return GamePage.fromJson(await _api.get('/games', query: params));
  }

  Future<Game> getGame(int id) async {
    return Game.fromJson(await _api.get('/games/$id'));
  }

  Future<List<Platform>> listPlatforms() async {
    final Map<String, dynamic> json = await _api.get('/platforms');
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map((dynamic item) => Platform.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<List<String>> listGenres() async {
    final Map<String, dynamic> json = await _api.get('/genres');
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw.map((dynamic item) => item as String).toList(growable: false);
  }
}
