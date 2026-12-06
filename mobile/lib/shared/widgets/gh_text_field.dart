import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';
import '../../core/theme/gh_shape.dart';

/// Campo de texto padrao do app (rotulo, dica e mensagem de erro).
class GhTextField extends StatelessWidget {
  const GhTextField({
    super.key,
    required this.label,
    required this.controller,
    this.hint,
    this.errorText,
    this.obscureText = false,
    this.keyboardType,
    this.textInputAction,
    this.autofillHints,
    this.onSubmitted,
    this.onChanged,
    this.enabled = true,
  });

  final String label;
  final TextEditingController controller;
  final String? hint;
  final String? errorText;
  final bool obscureText;
  final TextInputType? keyboardType;
  final TextInputAction? textInputAction;
  final Iterable<String>? autofillHints;
  final ValueChanged<String>? onSubmitted;
  final ValueChanged<String>? onChanged;
  final bool enabled;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text(
          label.toUpperCase(),
          style: GhFonts.labelStyle(color: AppColors.textMuted),
        ),
        const SizedBox(height: 6),
        TextField(
          controller: controller,
          obscureText: obscureText,
          enabled: enabled,
          keyboardType: keyboardType,
          textInputAction: textInputAction,
          autofillHints: autofillHints,
          onSubmitted: onSubmitted,
          onChanged: onChanged,
          style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
          cursorColor: AppColors.brandSoft,
          decoration: InputDecoration(
            hintText: hint,
            errorText: errorText,
            enabledBorder: GhShapes.field(border: AppColors.border),
            focusedBorder: GhShapes.field(border: AppColors.brand, width: 1.5),
            disabledBorder: GhShapes.field(border: AppColors.border),
            errorBorder: GhShapes.field(border: AppColors.danger),
            focusedErrorBorder: GhShapes.field(border: AppColors.danger, width: 1.5),
          ),
        ),
      ],
    );
  }
}
