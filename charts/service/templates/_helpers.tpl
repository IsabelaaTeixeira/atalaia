{{- define "service.selector" -}}
app.kubernetes.io/name: {{ .Release.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "service.labels" -}}
{{ include "service.selector" . }}
app.kubernetes.io/version: {{ .Values.image.tag | trunc 63 | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
atalaia/team: {{ .Values.team }}
{{- end }}

{{- define "service.image" -}}
{{ .Values.image.repository }}:{{ .Values.image.tag }}
{{- end }}

{{- define "service.env" -}}
{{- if or .Values.env .Values.secretEnv .Values.telemetry.endpoint }}
env:
  {{- with .Values.telemetry }}
  {{- if .endpoint }}
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: {{ .endpoint | quote }}
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: {{ printf "deployment.environment.name=%s" .environment | quote }}
  - name: OTEL_GO_X_PER_SERIES_START_TIMESTAMPS # lets Prometheus count the first errors of an outage
    value: "true"
  {{- end }}
  {{- end }}
  {{- range $name, $value := .Values.env }}
  - name: {{ $name }}
    value: {{ $value | quote }}
  {{- end }}
  {{- range $name, $ref := .Values.secretEnv }}
  - name: {{ $name }}
    valueFrom:
      secretKeyRef:
        name: {{ $ref.name }}
        key: {{ $ref.key }}
  {{- end }}
{{- end }}
{{- end }}

{{- define "service.podSecurity" -}}
automountServiceAccountToken: false
securityContext:
  runAsNonRoot: true
  seccompProfile:
    type: RuntimeDefault
{{- end }}

{{- define "service.containerSecurity" -}}
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: [ALL]
{{- end }}

{{/* Fewest copies the service may have. */}}
{{- define "service.minReplicas" -}}
{{- if .Values.autoscaling.enabled }}{{ .Values.autoscaling.min }}{{ else }}{{ .Values.replicas }}{{ end }}
{{- end }}

{{- define "service.egress" -}}
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
    ports: [{ protocol: UDP, port: 53 }, { protocol: TCP, port: 53 }]
  {{- range .Values.network.connectTo }}
  - to:
      - podSelector:
          matchLabels:
            {{- toYaml .labels | nindent 12 }}
        {{- with .namespace }}
        namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: {{ . }}
        {{- end }}
    ports: [{ protocol: TCP, port: {{ .port }} }]
  {{- end }}
{{- end }}
