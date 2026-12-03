pipeline {
    agent any

    stages {
        stage('Checkout Application') {
            steps {
                dir('source') {
                    git branch: 'Ánh',
                        url: 'https://github.com/Linh1310/Group17-DevOps-CI-CD-Pipeline.git'
                }
            }
        }

        stage('Install Dependencies') {
            steps {
                dir('source/app') {
                    sh 'npm ci'
                }
            }
        }

        stage('Unit Test') {
            steps {
                dir('source/app') {
                    sh '''
                        mkdir -p coverage
                        node --test --experimental-test-coverage --test-reporter=spec --test-reporter-destination=stdout --test-reporter=lcov --test-reporter-destination=coverage/lcov.info tests/server.test.js
                        sed -i -e "s|^SF:src/|SF:app/src/|" -e "s|^SF:[.]/src/|SF:app/src/|" -e "s|^SF:tests/|SF:app/tests/|" coverage/lcov.info
                    '''
                }
            }
        }

        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner-CLI'

                    dir('source') {
                        withSonarQubeEnv('SonarQube-Local') {
                            sh """
                                "${scannerHome}/bin/sonar-scanner" \
                                -Dsonar.projectKey=devops-ci-cd \
                                -Dsonar.sources=app/src \
                                -Dsonar.tests=app/tests \
                                -Dsonar.javascript.lcov.reportPaths=app/coverage/lcov.info \
                                -Dsonar.exclusions=**/node_modules/** \
                                -Dsonar.sourceEncoding=UTF-8
                            """
                        }
                    }
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 10, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }
    }
}
