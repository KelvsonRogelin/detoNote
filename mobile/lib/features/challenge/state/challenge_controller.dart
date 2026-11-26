import 'package:flutter/foundation.dart';

import '../../../core/models/challenge.dart';
import '../../../core/network/api_exception.dart';
import '../data/challenge_repository.dart';

enum ChallengeLoadStatus { loading, loaded, error }

/// Estado da secao "Desafios": metas de jogos zerados e o check-in diario.
///
/// O progresso vem pronto do servidor (derivado da biblioteca), entao o
/// controller apenas guarda a lista e o resumo do habito.
class ChallengeController extends ChangeNotifier {
  ChallengeController(this._repository);

  final ChallengeRepository _repository;

  ChallengeLoadStatus _status = ChallengeLoadStatus.loading;
  List<Challenge> _challenges = const <Challenge>[];
  ChallengeStatus? _filter;
  Checkin _checkin = Checkin.empty;
  String? _errorMessage;

  ChallengeLoadStatus get status => _status;
  List<Challenge> get challenges => _challenges;
  ChallengeStatus? get filter => _filter;
  Checkin get checkin => _checkin;
  String? get errorMessage => _errorMessage;

  int get activeCount => _challenges
      .where((Challenge item) => item.status == ChallengeStatus.active)
      .length;
  int get completedCount => _challenges
      .where((Challenge item) => item.status == ChallengeStatus.completed)
      .length;

  /// Desafios visiveis conforme o filtro selecionado (null = todos).
  List<Challenge> get visibleChallenges => _filter == null
      ? _challenges
      : _challenges
            .where((Challenge item) => item.status == _filter)
            .toList(growable: false);

  void setFilter(ChallengeStatus? status) {
    _filter = status;
    notifyListeners();
  }

  Future<void> load() async {
    _status = ChallengeLoadStatus.loading;
    _errorMessage = null;
    notifyListeners();
    await _reload();
  }

  Future<void> refresh() => load();

  /// Cria um desafio. Lanca [ApiException] em caso de erro.
  Future<Challenge> create({
    required int targetCount,
    required int durationValue,
    required ChallengeUnit durationUnit,
    String? title,
  }) async {
    final Challenge created = await _repository.create(
      targetCount: targetCount,
      durationValue: durationValue,
      durationUnit: durationUnit,
      title: title,
    );
    _challenges = _sorted(<Challenge>[created, ..._challenges]);
    _status = ChallengeLoadStatus.loaded;
    notifyListeners();
    return created;
  }

  /// Cancela um desafio (mantem o historico). Lanca [ApiException] em erro.
  Future<void> cancel(int id) async {
    final Challenge updated = await _repository.cancel(id);
    _challenges = _sorted(
      _challenges
          .map((Challenge item) => item.id == id ? updated : item)
          .toList(growable: false),
    );
    notifyListeners();
  }

  /// Remove um desafio. Lanca [ApiException] em caso de erro.
  Future<void> remove(int id) async {
    await _repository.remove(id);
    _challenges = _challenges
        .where((Challenge item) => item.id != id)
        .toList(growable: false);
    notifyListeners();
  }

  /// Registra o check-in de hoje e atualiza o resumo. Lanca [ApiException].
  Future<void> checkinToday() async {
    _checkin = await _repository.checkin();
    notifyListeners();
  }

  Future<void> _reload() async {
    try {
      final List<Challenge> loaded = await _repository.list();
      _checkin = await _repository.today();
      _challenges = _sorted(loaded);
      _status = ChallengeLoadStatus.loaded;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      _status = ChallengeLoadStatus.error;
    }
    notifyListeners();
  }

  /// Ativos primeiro; dentro de cada grupo, o mais recente no topo.
  List<Challenge> _sorted(List<Challenge> items) {
    return items.toList()
      ..sort((Challenge a, Challenge b) {
        final int byActive = (a.isActive ? 0 : 1).compareTo(b.isActive ? 0 : 1);
        if (byActive != 0) return byActive;
        return b.createdAt.compareTo(a.createdAt);
      });
  }
}
