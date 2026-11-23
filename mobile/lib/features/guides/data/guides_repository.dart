import '../../../core/models/guide.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos detonados publicados (`/guides`).
class GuidesRepository {
  GuidesRepository(this._api);

  final ApiClient _api;

  /// Lista/busca os detonados publicados. Todos os filtros sao opcionais.
  Future<List<Guide>> listGuides({String? query, int? gameId}) async {
    final Map<String, String> params = <String, String>{};
    final String trimmedQuery = query?.trim() ?? '';
    if (trimmedQuery.isNotEmpty) params['q'] = trimmedQuery;
    if (gameId != null) params['game_id'] = '$gameId';

    final Map<String, dynamic> json =
        await _api.get('/guides', query: params.isEmpty ? null : params);
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw.map((dynamic item) => Guide.fromJson(item as Map<String, dynamic>)).toList(
          growable: false,
        );
  }

  /// Detalhe do detonado (inclui as secoes).
  Future<Guide> getGuide(String slug) async {
    return Guide.fromJson(await _api.get('/guides/$slug'));
  }
}
