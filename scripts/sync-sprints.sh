#!/usr/bin/env bash
set -euo pipefail

repo=${GITHUB_REPOSITORY:?}
api="repos/$repo"

if [[ ${GITHUB_EVENT_NAME:-} != issue_comment ]]; then
  while IFS='|' read -r label color description; do
    gh label create "$label" --repo "$repo" --color "$color" --description "$description" --force
  done <<'LABELS'
sprint-1|1d76db|Первый спринт — данные и оценка МНК
sprint-2|5319e7|Второй спринт — диагностика и защита
P1|b60205|Критично для основного результата
P2|fbca04|Второй приоритет
ready|0e8a16|Работу можно начинать
blocked|d93f0b|Ожидает результат связанной задачи
data|0075ca|Исходные данные и аналитическая выборка
statistics|0052cc|Оценка модели и статистические проверки
research|9b59b6|Вопрос исследования и экономическая интерпретация
infrastructure|455a64|Окружение, проверки и воспроизводимость
delivery|2a9d8f|Презентация и материалы защиты
coordination|c5def5|Совместное планирование и ревью
sprint-tracker|bfdadc|Общий список задач спринтов
LABELS

  milestones=$(gh api --paginate "$api/milestones?state=all&per_page=100" | jq -s 'add')
  while IFS='|' read -r label title; do
    milestone=$(jq -c --arg title "$title" '.[] | select(.title == $title)' <<<"$milestones")
    if [[ -z $milestone ]]; then
      milestone=$(gh api "$api/milestones" -f title="$title")
    fi
    [[ $(jq -r .state <<<"$milestone") == open ]] || continue
    number=$(jq -r .number <<<"$milestone")
    gh api --paginate "$api/issues?state=open&milestone=none&labels=$label&per_page=100" |
      jq -sr '.[][] | select(.pull_request == null) |
        select([.labels[].name | select(. == "sprint-1" or . == "sprint-2")] | length == 1) | .number' |
      while read -r issue; do
        unassigned=$(gh api "$api/issues/$issue" --jq '.state == "open" and .milestone == null')
        if [[ $unassigned == true ]]; then
          gh api -X PATCH "$api/issues/$issue" -F milestone="$number" --silent
        fi
      done
  done <<'SPRINTS'
sprint-1|Спринт 1 · Данные и МНК
sprint-2|Спринт 2 · Диагностика и защита
SPRINTS
fi

gh api --paginate "$api/issues?state=open&per_page=100" |
  jq -r '.[] | select(.pull_request == null and (.number == 2 or .number == 7 or .number == 9)) |
    select(all(.assignees[]; (.login | ascii_downcase) != "levonidor")) | .number' |
  while read -r issue; do
    endpoint="$api/issues/$issue/assignees"
    if response=$(gh api "$endpoint/Levonidor" --include 2>&1); then
      gh api "$endpoint" -f 'assignees[]=Levonidor' --silent
    elif [[ $response == *'HTTP 404'* || $response == HTTP/*' 404'* ]]; then
      echo "Levonidor is not yet eligible for assignment on #$issue."
    else
      echo "$response" >&2
      exit 1
    fi
  done
