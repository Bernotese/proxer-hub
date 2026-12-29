# Managed by Proxer (module gitlab-agents)
mode, path, target = ARGV
NAME = 'proxer-ai-company'
admin = User.find_by_username!('root')
group = Group.find_by_full_path(path)
tokens = -> { group ? PersonalAccessToken.where(user_id: group.members.map(&:user_id), name: NAME, revoked: false).to_a : [] }

if mode == 'revoke'
  tokens.call.each(&:revoke!)
  exit 0
end

value = $stdin.read.strip
abort 'No token on stdin' if value.length < 20
settings = ApplicationSetting.current
listed = target.to_s.empty? || Array(settings.outbound_local_requests_whitelist).include?(target)
current = PersonalAccessToken.find_by_token(value)
good = group && current && !current.revoked? && current.expires_at > Date.today + 30 && tokens.call.include?(current)

if mode == 'check'
  exit(good && listed ? 0 : 1)
end

unless group
  params = { name: path, path: path, visibility_level: Gitlab::VisibilityLevel::PRIVATE,
             organization_id: Organizations::Organization.first.id }
  made = Groups::CreateService.new(admin, params).execute
  group = Group.find_by_full_path(path)
  abort "Group not created: #{made.respond_to?(:message) ? made.message : made.inspect}" unless group
end

unless good
  if current
    abort 'This token value belongs to another token' unless current.name == NAME
    current.update_columns(expires_at: Date.today + 364, revoked: false)
  else
    tokens.call.each(&:revoke!)
    made = ResourceAccessTokens::CreateService.new(admin, group,
      { name: NAME, scopes: ['api'], access_level: Gitlab::Access::MAINTAINER, expires_at: Date.today + 364,
        organization_id: group.organization_id }).execute
    abort "Token not created: #{made.message}" unless made.success?
    pat = made.payload[:access_token]
    pat.set_token(value)
    pat.save!
  end
end

unless listed
  settings.update!(outbound_local_requests_whitelist: Array(settings.outbound_local_requests_whitelist) + [target])
end
puts 'done'
