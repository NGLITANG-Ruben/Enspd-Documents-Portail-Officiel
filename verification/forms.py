from django import forms


class ImportCSVForm(forms.Form):
    source = forms.CharField(
        label="Source de la liste", max_length=100, help_text="Exemple : Concours 2019"
    )
    fichier = forms.FileField(label="Fichier CSV")

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        if not fichier.name.lower().endswith(".csv"):
            raise forms.ValidationError("Le fichier doit être au format .csv.")
        if fichier.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Le fichier dépasse 2 Mo.")
        return fichier