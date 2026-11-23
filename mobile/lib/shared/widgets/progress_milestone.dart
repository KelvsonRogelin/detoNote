import 'package:flutter/material.dart';

import '../../core/models/library.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/gh_shape.dart';

/// Trilha de progresso em marcos (modelo A').
///
/// Sao [ProgressStage.segments] segmentos chanfrados; cada estagio acende um,
/// entao "Zerado" preenche a barra por inteiro. Como o modelo tem apenas cinco
/// valores, a trilha nunca fica "quase cheia" por um numero impreciso — e
/// permanece visivel ate em "Nao iniciado".
class GhProgressTrack extends StatelessWidget {
  const GhProgressTrack({super.key, required this.stage, this.height = 11});

  final ProgressStage stage;
  final double height;

  @override
  Widget build(BuildContext context) {
    final int lit = stage.filledSegments;

    return Row(
      children: <Widget>[
        for (int i = 0; i < ProgressStage.segments; i++) ...<Widget>[
          if (i > 0) const SizedBox(width: 3),
          Expanded(
            child: Container(
              height: height,
              decoration: ShapeDecoration(
                color: i < lit ? AppColors.brand : AppColors.surfaceHigh,
                shape: GhShapes.small(
                  border: i < lit ? AppColors.brand : AppColors.border,
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}

/// Seletor de estagios: o controle que substitui o slider de 0 a 100.
///
/// Cada botao e um marco nomeado, chanfrado e em mono caixa alta, para que o
/// jogador escolha um estado — nao um numero.
class GhStagePicker extends StatelessWidget {
  const GhStagePicker({
    super.key,
    required this.value,
    required this.onChanged,
  });

  final ProgressStage value;
  final ValueChanged<ProgressStage>? onChanged;

  @override
  Widget build(BuildContext context) {
    return Row(
      // Sem "stretch": a altura de cada botao vem do SizedBox interno, e o
      // seletor pode ser usado dentro de colunas rolaveis (altura infinita).
      crossAxisAlignment: CrossAxisAlignment.center,
      children: <Widget>[
        for (final ProgressStage stage in ProgressStage.values) ...<Widget>[
          if (stage.index > 0) const SizedBox(width: 3),
          Expanded(
            child: _StageButton(
              stage: stage,
              selected: stage == value,
              onTap: onChanged != null ? () => onChanged!(stage) : null,
            ),
          ),
        ],
      ],
    );
  }
}

class _StageButton extends StatelessWidget {
  const _StageButton({
    required this.stage,
    required this.selected,
    required this.onTap,
  });

  final ProgressStage stage;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    // "Nao iniciado" e o unico rotulo longo: quebra em duas linhas.
    final String label = stage == ProgressStage.notStarted
        ? 'NÃO\nINICIADO'
        : stage.upperLabel;

    final Color background = selected ? AppColors.brand : AppColors.surfaceHigh;
    final Color foreground = selected
        ? AppColors.onBrand
        : (onTap == null
            ? AppColors.textMuted.withValues(alpha: 0.5)
            : AppColors.textMuted);

    return SizedBox(
      height: 46,
      child: Material(
        color: background,
        shape: GhShapes.small(
          border: selected ? AppColors.brand : AppColors.border,
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Center(
            child: Text(
              label,
              textAlign: TextAlign.center,
              maxLines: 2,
              style: GhFonts.labelStyle(
                color: foreground,
                size: 9,
                spacing: 0.6,
                weight: FontWeight.w700,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
