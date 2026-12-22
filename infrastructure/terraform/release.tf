variable "github_oidc_provider_arn" {
  type    = string
  default = ""
}
variable "github_repository" {
  type    = string
  default = ""
}
resource "aws_iam_role" "github_release" {
  count       = var.github_oidc_provider_arn != "" && var.github_repository != "" ? 1 : 0
  name_prefix = "${var.name}-release-"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity",
    Principal = { Federated = var.github_oidc_provider_arn },
    Condition = { StringEquals = {
      "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com",
      "token.actions.githubusercontent.com:sub" = "repo:${var.github_repository}:environment:aws-release"
    } }
  }] })
}
resource "aws_iam_role_policy" "github_release" {
  count = length(aws_iam_role.github_release)
  role  = aws_iam_role.github_release[0].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
    { Effect = "Allow", Action = ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage"], Resource = aws_ecr_repository.app.arn }
  ] })
}
output "github_release_role_arn" { value = length(aws_iam_role.github_release) == 0 ? null : aws_iam_role.github_release[0].arn }
