# Find the current Amazon Linux 2023 ARM64 image.
data "aws_ssm_parameter" "amazon_linux" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

resource "aws_instance" "server" {
  ami           = data.aws_ssm_parameter.amazon_linux.value
  instance_type = "t4g.small"

  subnet_id                   = var.subnet_id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.server.id]
  iam_instance_profile        = aws_iam_instance_profile.server.name

  # Avoid additional charges for surplus CPU credits.
  credit_specification {
    cpu_credits = "standard"
  }

  # Require the newer, token-based instance metadata protocol.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  root_block_device {
    volume_size           = 16
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name = var.name
  }

  depends_on = [
    aws_iam_role_policy_attachment.session_manager
  ]
  user_data                   = file("${path.module}/bootstrap.sh")
  user_data_replace_on_change = true
}

output "instance_id" {
  description = "Server ID used to start a Session Manager connection."
  value       = aws_instance.server.id
}