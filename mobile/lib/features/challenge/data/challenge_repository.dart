import '../../../core/models/challenge.dart';
import '../../../core/network/api_client.dart';

/// Acesso aos endpoints de desafios (`/challenges`) e do check-in (`/checkins`).
class ChallengeRepository {
  ChallengeRepository(this._api);

  final ApiClient _api;

  /// Lista os desafios do usuario. `status` e opcional (filtro no servidor).
  Future<List<Challenge>> list({ChallengeStatus? status}) async {
    final Map<String, String>? query = status == null
        ? null
        : <String, String>{'status': status.value};
    final Map<String, dynamic> json = await _api.get('/challenges', query: query);
    final List<dynamic> raw = json['data'] as List<dynamic>? ?? const <dynamic>[];
    return raw
        .map((dynamic item) => Challenge.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  /// Cria um desafio (ex.: zerar 4 jogos em 1 mes). O prazo comeca hoje.
  Future<Challenge> create({
    required int targetCount,
    required int durationValue,
    required ChallengeUnit durationUnit,
    String? title,
  }) async {
    final Map<String, dynamic> body = <String, dynamic>{
      'target_count': targetCount,
      'duration_value': durationValue,
      'duration_unit': durationUnit.value,
      if (title != null && title.isNotEmpty) 'title': title,
    };
    return Challenge.fromJson(await _api.post('/challenges', body: body));
  }

  /// Cancela um desafio: mantem o historico e apenas muda o status.
  Future<Challenge> cancel(int id) async {
    return Challenge.fromJson(await _api.post('/challenges/$id/cancel'));
  }

  Future<void> remove(int id) async {
    await _api.delete('/challenges/$id');
  }

  /// Estado do check-in de hoje ("joguei hoje").
  Future<Checkin> today() async {
    return Checkin.fromJson(await _api.get('/checkins/today'));
  }

  /// Registra o check-in de hoje (idempotente no mesmo dia).
  Future<Checkin> checkin() async {
    return Checkin.fromJson(await _api.post('/checkins/today'));
  }
}
