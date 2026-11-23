import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/gh_shape.dart';

/// Check "Comprado": marcador que esconde os links de compra do jogo.
///
/// Aparece no cabeçalho da seção "Onde comprar", tanto no detalhe do jogo
/// quanto na folha da biblioteca. Marcar e desmarcar é sempre permitido.
class BoughtCheckbox extends StatelessWidget {
  const BoughtCheckbox({
    super.key,
    required this.value,
    required this.onChanged,
  });

  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: () => onChanged(!value),
      borderRadius: BorderRadius.circular(4),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            SizedBox(
              width: 22,
              height: 22,
              child: Checkbox(
                value: value,
                onChanged: (bool? selected) => onChanged(selected ?? false),
                activeColor: AppColors.brand,
                checkColor: AppColors.onBrand,
                side: BorderSide(color: AppColors.borderStrong),
                visualDensity: VisualDensity.compact,
              ),
            ),
            const SizedBox(width: 6),
            Text(
              'Comprado',
              style: TextStyle(
                color: value ? AppColors.success : AppColors.textMuted,
                fontSize: 12,
                fontWeight: value ? FontWeight.w700 : FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Aviso exibido no lugar dos links quando o jogo já foi marcado como comprado.
class BoughtNotice extends StatelessWidget {
  const BoughtNotice({super.key, this.message});

  /// Texto do aviso. O padrão explica como reexibir os links.
  final String? message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: ShapeDecoration(
        color: AppColors.success.withValues(alpha: 0.10),
        shape: GhShapes.small(border: AppColors.success.withValues(alpha: 0.4)),
      ),
      child: Row(
        children: <Widget>[
          Icon(Icons.check_circle_outline, size: 16, color: AppColors.success),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message ??
                  'Você marcou este jogo como comprado. Desmarque para ver os links de compra.',
              style: TextStyle(
                color: AppColors.textMuted,
                fontSize: 12,
                height: 1.3,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
