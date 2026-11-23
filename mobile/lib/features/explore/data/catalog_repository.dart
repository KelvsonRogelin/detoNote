import '../../../core/models/catalog.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints publicos do catalogo (`/games`, `/platforms`, `/genres`).
class CatalogRepository {
  CatalogRepository(this._api);

  final ApiClient _api;

  /// Lista/busca jogos. Todos os filtros sao opcionais.
  Future<GamePage> searchGames({
    String? query,
    int? platformId,
    String? genre,
    bool newReleases = false,
    int page = 1,
    int pageSize = 20,
  }) async {
    final Map<String, String> params = <String, String>{
      'page': '$page',
      'page_size': '$pageSize',
    };
    final String trimmedQuery = query?.trim() ?? '';
    if (trimmedQuery.isNotEmpty) params['q'] = trimmedQuery;
    if (platformId != null) params['platform_id'] = '$platformId';
    if (genre != null && genre.trim().isNotEmpty) params['genre'] = genre.trim();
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
