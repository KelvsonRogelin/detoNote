import 'package:flutter/material.dart';

import '../../../core/models/challenge.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../state/challenge_controller.dart';

/// Abre a folha "Novo desafio". Retorna `true` quando um desafio e criado.
///
/// `library` traz os jogos da biblioteca do jogador (para fixar no desafio).
/// E passado de fora porque o [LibraryScope] fica abaixo do [MaterialApp] e
/// nao alcanca a folha modal.
Future<bool?> showChallengeCreateSheet(
  BuildContext context,
  ChallengeController controller, {
  List<LibraryEntry> library = const <LibraryEntry>[],
}) {
  return showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    constraints: BoxConstraints(
      maxHeight: MediaQuery.sizeOf(context).height * 0.9,
    ),
    builder: (BuildContext context) =>
        _ChallengeCreateSheet(controller: controller, library: library),
  );
}

/// Formulario da meta: quantos jogos zerar e em quanto tempo.
class _ChallengeCreateSheet extends StatefulWidget {
  const _ChallengeCreateSheet({required this.controller, required this.library});

  final ChallengeController controller;
  final List<LibraryEntry> library;

  @override
  State<_ChallengeCreateSheet> createState() => _ChallengeCreateSheetState();
}

class _ChallengeCreateSheetState extends State<_ChallengeCreateSheet> {
  final TextEditingController _target = TextEditingController(text: '4');
  final TextEditingController _duration = TextEditingController(text: '1');
  final TextEditingController _title = TextEditingController();
  ChallengeUnit _unit = ChallengeUnit.months;
  final Set<int> _pinned = <int>{};
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _target.dispose();
    _duration.dispose();
    _title.dispose();
    super.dispose();
  }

  /// Previa da meta, no mesmo formato do titulo automatico do servidor.
  String get _preview {
    final int target = int.tryParse(_target.text.trim()) ?? 0;
    final int value = int.tryParse(_duration.text.trim()) ?? 0;
    if (target < 1 || value < 1) return 'Informe a quantidade e o prazo.';
    final String gameWord = target == 1 ? 'jogo' : 'jogos';
    return 'Zerar $target $gameWord em $value ${_unit.labelFor(value)}';
  }

  Future<void> _submit() async {
    final int? target = int.tryParse(_target.text.trim());
    final int? value = int.tryParse(_duration.text.trim());

    if (target == null || target < 1 || target > 365) {
      setState(() => _error = 'Informe de 1 a 365 jogos.');
      return;
    }
    if (value == null || value < 1 || value > 365) {
      setState(() => _error = 'Informe um prazo de 1 a 365.');
      return;
    }
    if (_pinned.length > target) {
      setState(
        () => _error =
            'Você fixou ${_pinned.length} jogos, mas a meta é $target. '
            'Reduza os jogos fixados ou aumente a meta.',
      );
      return;
    }

    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final String title = _title.text.trim();
      await widget.controller.create(
        targetCount: target,
        durationValue: value,
        durationUnit: _unit,
        title: title.isEmpty ? null : title,
        gameIds: _pinned.toList(growable: false),
      );
      if (!mounted) return;
      Navigator.of(context).pop(true);
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _saving = false;
        _error = error.message;
      });
    }
  }

  /// Secao de jogos fixados: um chip por jogo da biblioteca do jogador.
  List<Widget> _pinnedGamesSection() {
    final List<LibraryEntry> library = widget.library;
    if (library.isEmpty) return const <Widget>[];
    return <Widget>[
      Text(
        'JOGOS ESPECÍFICOS (OPCIONAL)',
        style: GhFonts.labelStyle(color: AppColors.textMuted),
      ),
      const SizedBox(height: 4),
      Text(
        'Os jogos fixados contam dentro da meta e precisam ser zerados no prazo.',
        style: TextStyle(
          color: AppColors.textMuted,
          fontSize: 11,
          height: 1.3,
        ),
      ),
      const SizedBox(height: 8),
      Wrap(
        spacing: 8,
        runSpacing: 8,
        children: library.map((LibraryEntry entry) {
          final bool selected = _pinned.contains(entry.game.id);
          return ChoiceChip(
            label: Text(entry.game.title),
            selected: selected,
            onSelected: _saving
                ? null
                : (_) => setState(() {
                    if (selected) {
                      _pinned.remove(entry.game.id);
                    } else {
                      _pinned.add(entry.game.id);
                    }
                  }),
            showCheckmark: false,
            labelStyle: GhFonts.labelStyle(
              color: selected ? AppColors.onBrand : AppColors.textMuted,
              size: 11,
              spacing: 0.6,
              weight: FontWeight.w600,
            ),
            backgroundColor: AppColors.surfaceHigh,
            selectedColor: AppColors.brand,
            side: BorderSide(
              color: selected ? AppColors.brand : AppColors.border,
            ),
            shape: GhShapes.small(
              border: selected ? AppColors.brand : AppColors.border,
            ),
          );
        }).toList(growable: false),
      ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
      ),
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: AppColors.border,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              'Novo desafio',
              style: TextStyle(
                color: AppColors.textPrimary,
                fontSize: 18,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              'O progresso é contado automaticamente: cada jogo marcado como '
              '“Concluído” na biblioteca avança o desafio.',
              style: TextStyle(
                color: AppColors.textMuted,
                fontSize: 12,
                height: 1.4,
              ),
            ),
            const SizedBox(height: 20),
            GhTextField(
              label: 'Quantos jogos zerar',
              controller: _target,
              enabled: !_saving,
              keyboardType: TextInputType.number,
              textInputAction: TextInputAction.next,
              hint: 'Ex.: 4',
            ),
            const SizedBox(height: 16),
            GhTextField(
              label: 'Prazo',
              controller: _duration,
              enabled: !_saving,
              keyboardType: TextInputType.number,
              textInputAction: TextInputAction.next,
              hint: 'Ex.: 1',
            ),
            const SizedBox(height: 12),
            Text(
              'UNIDADE',
              style: GhFonts.labelStyle(color: AppColors.textMuted),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: ChallengeUnit.values
                  .map(
                    (ChallengeUnit unit) => ChoiceChip(
                      label: Text(unit.label),
                      selected: _unit == unit,
                      onSelected: _saving
                          ? null
                          : (_) => setState(() => _unit = unit),
                      showCheckmark: false,
                      labelStyle: GhFonts.labelStyle(
                        color: _unit == unit
                            ? AppColors.onBrand
                            : AppColors.textMuted,
                        size: 11,
                        spacing: 0.6,
                        weight: FontWeight.w600,
                      ),
                      backgroundColor: AppColors.surfaceHigh,
                      selectedColor: AppColors.brand,
                      side: BorderSide(
                        color: _unit == unit
                            ? AppColors.brand
                            : AppColors.border,
                      ),
                      shape: GhShapes.small(
                        border: _unit == unit
                            ? AppColors.brand
                            : AppColors.border,
                      ),
                    ),
                  )
                  .toList(growable: false),
            ),
            const SizedBox(height: 16),
            GhTextField(
              label: 'Título (opcional)',
              controller: _title,
              enabled: !_saving,
              textInputAction: TextInputAction.done,
              hint: 'Ex.: Maratona de férias',
            ),
            const SizedBox(height: 18),
            ..._pinnedGamesSection(),
            const SizedBox(height: 18),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              decoration: ShapeDecoration(
                color: AppColors.brand.withValues(alpha: 0.10),
                shape: GhShapes.small(
                  border: AppColors.brand.withValues(alpha: 0.4),
                ),
              ),
              child: Row(
                children: <Widget>[
                  Icon(Icons.flag_outlined, size: 18, color: AppColors.brandSoft),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      _preview,
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            if (_error != null) ...<Widget>[
              const SizedBox(height: 14),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Icon(Icons.error_outline, color: AppColors.danger, size: 18),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _error!,
                      style: TextStyle(
                        color: AppColors.danger,
                        fontSize: 13,
                        height: 1.3,
                      ),
                    ),
                  ),
                ],
              ),
            ],
            const SizedBox(height: 20),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _saving ? null : _submit,
                child: _saving
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Criar desafio'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
