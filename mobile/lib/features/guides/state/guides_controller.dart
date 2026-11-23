import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../../core/models/guide.dart';
import '../../../core/network/api_exception.dart';
import '../data/guides_repository.dart';

enum GuidesStatus { loading, loaded, error }

/// Estado da aba "Guias": lista de detonados publicados com busca por titulo.
class GuidesController extends ChangeNotifier {
  GuidesController(this._repository);

  final GuidesRepository _repository;

  /// Aguarda o usuario parar de digitar antes de consultar a API.
  static const Duration _searchDebounce = Duration(milliseconds: 350);

  GuidesStatus _status = GuidesStatus.loading;
  List<Guide> _guides = const <Guide>[];
  String _query = '';
  String? _errorMessage;
  Timer? _debounceTimer;

  GuidesStatus get status => _status;
  List<Guide> get guides => _guides;
  String get query => _query;
  String? get errorMessage => _errorMessage;
  bool get hasFilter => _query.trim().isNotEmpty;

  Future<void> load() => _fetch();

  void onQueryChanged(String value) {
    _query = value;
    _debounceTimer?.cancel();
    _debounceTimer = Timer(_searchDebounce, _fetch);
  }

  Future<void> retry() => _fetch();

  Future<void> _fetch() async {
    _status = GuidesStatus.loading;
    _errorMessage = null;
    notifyListeners();

    try {
      _guides = await _repository.listGuides(query: _query);
      _status = GuidesStatus.loaded;
    } on ApiException catch (error) {
      _errorMessage = error.message;
      _status = GuidesStatus.error;
    }
    notifyListeners();
  }

  @override
  void dispose() {
    _debounceTimer?.cancel();
    super.dispose();
  }
}
