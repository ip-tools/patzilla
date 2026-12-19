{{/*
Common names and labels for the PatZilla chart.
*/}}
{{- define "patzilla.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "patzilla.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- if contains $name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end -}}

{{- define "patzilla.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "patzilla.selectorLabels" -}}
app.kubernetes.io/name: {{ include "patzilla.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "patzilla.labels" -}}
helm.sh/chart: {{ include "patzilla.chart" . }}
{{ include "patzilla.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "patzilla.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "patzilla.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}

{{- define "patzilla.credentials.secretName" -}}
{{- default (printf "%s-credentials" (include "patzilla.fullname" .)) .Values.credentials.existingSecret -}}
{{- end -}}

{{- define "patzilla.config.secretName" -}}
{{- printf "%s-config" (include "patzilla.fullname" .) -}}
{{- end -}}

{{/*
MongoDB resource names and labels.
*/}}
{{- define "patzilla.mongodb.fullname" -}}
{{- printf "%s-mongodb" (include "patzilla.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "patzilla.mongodb.selectorLabels" -}}
app.kubernetes.io/name: {{ include "patzilla.name" . }}-mongodb
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/component: database
{{- end -}}

{{- define "patzilla.mongodb.labels" -}}
helm.sh/chart: {{ include "patzilla.chart" . }}
{{ include "patzilla.mongodb.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}
